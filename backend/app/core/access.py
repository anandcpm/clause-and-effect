"""Access control for a shared (cloud-hosted) deployment.

Three small pieces, all off unless configured, so local use is unchanged:

* a shared-password gate: POST /api/auth/login sets a signed, HttpOnly cookie that carries a
  random visitor id; every other /api route except the health probe requires it;
* per-IP rate limits on the routes that call the LLM;
* the visitor id, which keeps each visitor's Assistant conversations private to them.

This is a demo gate, not identity: personas stay simulated. Real SSO (OIDC) would replace
`ACCESS_PASSWORD` and set the visitor id from a verified identity instead.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import Settings

COOKIE = "ce_access"
OPEN_PATHS = {"/api/auth/status", "/api/auth/login", "/api/auth/logout", "/api/healthz"}
# Routes that call the LLM, with how many "requests" each counts as (an eval run asks the
# model once per question, so it weighs more than a single answer).
LLM_ROUTES = {("POST", "/api/chat/stream"): 1, ("POST", "/api/playground/run"): 1,
              ("POST", "/api/evals/runs"): 5}
LOGIN_ATTEMPTS, LOGIN_WINDOW_S = 10, 15 * 60


def enabled(s: Settings) -> bool:
    return bool(s.access_password)


def _key(s: Settings) -> bytes:
    return (s.session_secret or "ce-session:" + s.access_password).encode()


def _sign(s: Settings, payload: str) -> str:
    mac = hmac.new(_key(s), payload.encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac).decode().rstrip("=")


def make_token(s: Settings, visitor: str | None = None) -> str:
    payload = f"{visitor or secrets.token_hex(8)}.{int(time.time()) + s.session_days * 86400}"
    return f"{payload}.{_sign(s, payload)}"


def read_token(s: Settings, token: str | None) -> str | None:
    """The visitor id, if the token is genuine and unexpired."""
    try:
        visitor, exp, sig = (token or "").split(".")
    except ValueError:
        return None
    if not hmac.compare_digest(sig, _sign(s, f"{visitor}.{exp}")) or int(exp) < time.time():
        return None
    return visitor


def password_ok(s: Settings, attempt: str) -> bool:
    return hmac.compare_digest(attempt.encode(), s.access_password.encode())


class RateLimiter:
    """Sliding-window counters per key, in memory (one instance of the app)."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, weight: int, limits: list[tuple[int, int]]) -> int | None:
        """Record `weight` hits unless that would break a (max, window_s) limit; returns the
        seconds to wait when it would, else None."""
        now = time.time()
        with self._lock:
            q = self._hits[key]
            longest = max((w for _, w in limits), default=0)
            while q and q[0] <= now - longest:
                q.popleft()
            for limit, window in limits:
                if limit <= 0:
                    continue
                recent = [t for t in q if t > now - window]
                if len(recent) + weight > limit:
                    return int(recent[max(0, len(recent) + weight - limit - 1)] + window - now) + 1
            q.extend([now] * weight)
            return None

    def recent(self, key: str, window: int) -> int:
        """How many hits `key` has in the last `window` seconds, without recording one."""
        now = time.time()
        with self._lock:
            return sum(1 for t in self._hits.get(key, ()) if t > now - window)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    # uvicorn runs with --proxy-headers in the container, so this is the visitor's address.
    return request.client.host if request.client else "unknown"


def gate(s: Settings, request: Request) -> JSONResponse | None:
    """Run before each /api request: returns a response to send instead, or None to proceed.
    Sets request.state.visitor."""
    path, method = request.url.path, request.method
    request.state.visitor = ""
    if enabled(s) and path not in OPEN_PATHS:
        visitor = read_token(s, request.cookies.get(COOKIE))
        if not visitor:
            return JSONResponse({"detail": "Sign in with the demo password."}, status_code=401)
        request.state.visitor = visitor
    weight = LLM_ROUTES.get((method, path))
    if weight:
        wait = limiter.allow("llm:" + client_ip(request), weight,
                             [(s.rate_limit_per_minute, 60), (s.rate_limit_per_day, 86400)])
        if wait:
            return JSONResponse(
                {"detail": f"Demo rate limit reached. Try again in {_human(wait)}."},
                status_code=429, headers={"Retry-After": str(wait)})
    return None


def login_allowed(request: Request) -> bool:
    """Only failed attempts count, so a visitor with the right password is never locked out."""
    return limiter.recent("login:" + client_ip(request), LOGIN_WINDOW_S) < LOGIN_ATTEMPTS


def record_failed_login(request: Request) -> None:
    limiter.allow("login:" + client_ip(request), 1, [(0, LOGIN_WINDOW_S)])  # record only


def _human(seconds: int) -> str:
    if seconds < 90:
        return f"{seconds} seconds"
    if seconds < 5400:
        return f"{round(seconds / 60)} minutes"
    return f"{round(seconds / 3600)} hours"

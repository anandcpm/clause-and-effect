from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from app.core import access
from app.core.config import Settings, get_settings

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    password: str


@router.get("/status")
def status(request: Request, s: Settings = Depends(get_settings)):
    required = access.enabled(s)
    signed_in = not required or bool(access.read_token(s, request.cookies.get(access.COOKIE)))
    return {"required": required, "authenticated": signed_in}


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response,
          s: Settings = Depends(get_settings)):
    if not access.enabled(s):
        return {"authenticated": True}
    if not access.login_allowed(request):
        raise HTTPException(429, "Too many sign-in attempts. Try again in 15 minutes.")
    if not access.password_ok(s, body.password):
        access.record_failed_login(request)
        raise HTTPException(401, "That password is not right.")
    response.set_cookie(access.COOKIE, access.make_token(s), max_age=s.session_days * 86400,
                        httponly=True, samesite="lax", path="/",
                        secure=request.url.scheme == "https")
    return {"authenticated": True}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(access.COOKIE, path="/")
    return {"authenticated": False}

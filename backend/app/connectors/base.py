"""PLACEHOLDER (Phase 4) — common interface for external data-source connectors.

A connector *pulls content in* (Google Drive, Slack, Jira, Confluence, GitHub, Salesforce,
Gong). It is deliberately separate from MCP (app/mcp), which lets the *assistant* call tools
at answer time. A connector's job ends when documents are handed to the IngestionPipeline.

Not implemented yet; this file fixes the contract so connectors can be added independently.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Iterator


@dataclass
class SourceDocument:
    external_id: str  # stable id in the source system (used for incremental sync)
    title: str
    filename: str  # extension decides the extractor (.md, .pdf, .docx, .txt)
    content: bytes
    department: str
    doc_type: str
    sensitivity: str  # mapped from source ACLs -> company | department | confidential
    updated_at: datetime
    url: str | None = None
    allowed_groups: list[str] = field(default_factory=list)  # future: real ACL sync
    extra: dict = field(default_factory=dict)


class Connector(ABC):
    name: str  # e.g. "Google Drive"

    @abstractmethod
    def authenticate(self) -> None:
        """OAuth / API token handshake. Secrets come from settings, never the frontend."""

    @abstractmethod
    def list_changed(self, since: datetime | None) -> Iterator[SourceDocument]:
        """Yield documents created or modified since the last sync (None = full sync)."""

    @abstractmethod
    def list_deleted(self, since: datetime | None) -> Iterator[str]:
        """Yield external ids removed in the source so their vectors can be deleted."""

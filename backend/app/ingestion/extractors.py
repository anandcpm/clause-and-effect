"""Step 2 of the pipeline: turn a file into plain text (+ optional front-matter metadata)."""
from __future__ import annotations

import io
import re

import yaml

SUPPORTED = {".pdf", ".md", ".markdown", ".txt", ".docx"}
_FRONTMATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)


class UnsupportedFileType(ValueError):
    pass


def split_frontmatter(text: str) -> tuple[dict, str]:
    m = _FRONTMATTER.match(text)
    if not m:
        return {}, text
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError:
        return {}, text
    return (meta if isinstance(meta, dict) else {}), text[m.end():]


def extract_text(filename: str, data: bytes) -> tuple[str, dict]:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED:
        raise UnsupportedFileType(f"Unsupported file type '{ext}'. Supported: "
                                  f"{', '.join(sorted(SUPPORTED))}")
    if ext in {".md", ".markdown", ".txt"}:
        text = data.decode("utf-8", errors="replace")
        meta, body = split_frontmatter(text)
        return body.strip(), meta
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or "").strip() for p in reader.pages]
        return "\n\n".join(p for p in pages if p), {}
    # .docx
    from docx import Document

    doc = Document(io.BytesIO(data))
    lines = []
    for p in doc.paragraphs:
        if not p.text.strip():
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        if style.startswith("heading"):
            level = "".join(ch for ch in style if ch.isdigit()) or "2"
            lines.append("#" * min(int(level), 6) + " " + p.text.strip())
        else:
            lines.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            lines.append(" | ".join(c.text.strip() for c in row.cells))
    return "\n\n".join(lines), {}

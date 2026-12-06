"""Step 3: split text into overlapping chunks.

Strategy (deliberately simple and explainable):
* Walk the document section by section (Markdown headings), remembering the current heading.
* Pack paragraphs into a chunk until `chunk_size` characters; oversize paragraphs are split
  on sentence boundaries.
* Start each new chunk with the last `overlap` characters of the previous one, so a fact that
  straddles a boundary is still retrievable.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_SENT = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Chunk:
    index: int
    text: str
    heading: str


def _pieces(paragraph: str, size: int) -> list[str]:
    if len(paragraph) <= size:
        return [paragraph]
    out, cur = [], ""
    for sent in _SENT.split(paragraph):
        while len(sent) > size:  # pathological: no sentence breaks
            out.append(sent[:size])
            sent = sent[size:]
        if len(cur) + len(sent) + 1 > size and cur:
            out.append(cur)
            cur = sent
        else:
            cur = f"{cur} {sent}".strip()
    if cur:
        out.append(cur)
    return out


def _tail(text: str, overlap: int) -> str:
    if overlap <= 0 or len(text) <= overlap:
        return text if overlap > 0 else ""
    cut = text[-overlap:]
    space = cut.find(" ")
    return cut[space + 1:] if 0 <= space < overlap // 2 else cut


def chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[Chunk]:
    if chunk_size < 100:
        raise ValueError("chunk_size must be >= 100 characters")
    overlap = max(0, min(overlap, chunk_size // 2))
    piece_limit = chunk_size - overlap

    # 1) Paragraph pieces, each tagged with the heading it sits under.
    pieces: list[tuple[str, str]] = []
    heading = ""
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        m = _HEADING.match(para.splitlines()[0])
        if m:
            heading = m.group(2).strip()
        pieces.extend((p, heading) for p in _pieces(para, piece_limit))

    # 2) Pack pieces into chunks, carrying an overlap tail into the next chunk.
    chunks: list[Chunk] = []
    buf, buf_heading, has_new = "", "", False
    for piece, h in pieces:
        if has_new and len(buf) + len(piece) + 2 > chunk_size:
            chunks.append(Chunk(len(chunks), buf.strip(), buf_heading))
            buf, has_new = _tail(buf.strip(), overlap), False
        if not has_new:
            buf_heading = h
        buf = f"{buf}\n\n{piece}" if buf else piece
        has_new = True
    if has_new and buf.strip():
        chunks.append(Chunk(len(chunks), buf.strip(), buf_heading))
    return chunks

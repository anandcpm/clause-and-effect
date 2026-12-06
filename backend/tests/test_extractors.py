import io

import pytest

from app.ingestion.extractors import UnsupportedFileType, extract_text


def test_markdown_frontmatter():
    text, meta = extract_text("a.md", b"---\ntitle: Hello\ndepartment: Sales\n---\n# Hello\n\nBody")
    assert meta == {"title": "Hello", "department": "Sales"}
    assert text.startswith("# Hello")


def test_txt():
    text, meta = extract_text("notes.txt", b"plain words")
    assert text == "plain words" and meta == {}


def test_docx():
    from docx import Document

    d = Document()
    d.add_heading("Quarterly Plan", level=1)
    d.add_paragraph("Ship Compliance Autopilot GA.")
    buf = io.BytesIO()
    d.save(buf)
    text, _ = extract_text("plan.docx", buf.getvalue())
    assert "# Quarterly Plan" in text and "Compliance Autopilot" in text


def _tiny_pdf(msg: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({msg}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + o + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % off for off in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(objs) + 1, xref)
    return out


def test_pdf():
    text, _ = extract_text("x.pdf", _tiny_pdf("Refunds within sixty days"))
    assert "Refunds within sixty days" in text


def test_unsupported():
    with pytest.raises(UnsupportedFileType):
        extract_text("image.png", b"...")

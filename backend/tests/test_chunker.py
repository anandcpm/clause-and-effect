import pytest

from app.ingestion.chunker import chunk_text

DOC = "# Policy\n\n" + "\n\n".join(
    f"## Section {i}\n\n" + " ".join(f"Sentence {i}.{j} explains a rule." for j in range(12))
    for i in range(6))


def test_chunks_respect_size_limit():
    chunks = chunk_text(DOC, chunk_size=400, overlap=80)
    assert len(chunks) > 3
    assert all(len(c.text) <= 400 for c in chunks)


def test_consecutive_chunks_overlap():
    chunks = chunk_text(DOC, chunk_size=400, overlap=80)
    for a, b in zip(chunks, chunks[1:]):
        assert a.text[-30:] in b.text, "tail of a chunk should start the next one"


def test_headings_tracked():
    chunks = chunk_text(DOC, chunk_size=400, overlap=0)
    assert any(c.heading == "Section 3" for c in chunks)


def test_no_text_is_lost():
    chunks = chunk_text(DOC, chunk_size=300, overlap=50)
    joined = " ".join(c.text for c in chunks)
    for i in range(6):
        assert f"Sentence {i}.11" in joined


def test_empty_and_invalid():
    assert chunk_text("   ") == []
    with pytest.raises(ValueError):
        chunk_text("x", chunk_size=50)

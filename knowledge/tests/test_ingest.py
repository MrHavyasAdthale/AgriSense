from pathlib import Path

import pytest

from ingest import build_chunks, chunk_text, parse_doc, split_sections

DOCS = Path(__file__).resolve().parent.parent / "docs"


def test_every_doc_has_required_metadata_and_source():
    for path in DOCS.glob("*.md"):
        meta, _ = parse_doc(path)
        assert meta["source_url"].startswith("https://")


def test_sections_become_topics():
    sections = split_sections("intro\n## Symptoms\nspots\n## Treatment\nremove leaves\n", "general")
    assert sections == [("general", "intro"), ("symptoms", "spots"), ("treatment", "remove leaves")]


def test_chunks_respect_max_size():
    text = "\n\n".join(["word " * 60] * 10)
    chunks = chunk_text(text, max_chars=400)
    assert len(chunks) > 1
    assert all(len(c) <= 400 for c in chunks)


def test_build_chunks_has_stable_ids_and_metadata():
    a, b = build_chunks(DOCS), build_chunks(DOCS)
    assert [c.id for c in a] == [c.id for c in b]
    assert len({c.id for c in a}) == len(a)
    topics = {c.metadata["topic"] for c in a}
    assert {"symptoms", "treatment", "prevention", "irrigation"} <= topics


def test_missing_front_matter_is_rejected(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text("no front matter")
    with pytest.raises(ValueError):
        parse_doc(bad)

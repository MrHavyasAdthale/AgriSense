"""Loads the agronomy knowledge base into ChromaDB (spec 3.6, Phase 0).

Each Markdown file in docs/ has YAML front matter (title, crop, disease,
language, source, source_url). Each "## <topic>" section (symptoms,
treatment, prevention, nutrition, rotation, irrigation) is split into chunks
of about 800 characters, embedded with a free local sentence-transformers
model and upserted into the "agri_knowledge" collection with its metadata.

Re-running is safe: chunk ids are stable, so chunks are updated, not duplicated.

Usage:
  python ingest.py --host localhost --port 8000
  python ingest.py --dry-run          # print chunks, no ChromaDB or model needed
"""
from __future__ import annotations

import argparse
import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

COLLECTION = "agri_knowledge"
DEFAULT_MODEL = "all-MiniLM-L6-v2"  # use paraphrase-multilingual-MiniLM-L12-v2 for Telugu/Hindi docs
MAX_CHARS = 800
REQUIRED_META = ("title", "crop", "language", "source", "source_url")
FRONT_MATTER = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)


@dataclass
class Chunk:
    id: str
    text: str
    metadata: dict


def parse_doc(path: Path) -> tuple[dict, str]:
    match = FRONT_MATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        raise ValueError(f"{path.name}: missing YAML front matter")
    meta = yaml.safe_load(match.group(1)) or {}
    missing = [k for k in REQUIRED_META if not meta.get(k)]
    if missing:
        raise ValueError(f"{path.name}: front matter is missing {missing}")
    return meta, match.group(2)


def split_sections(body: str, default_topic: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    topic, lines = default_topic, []
    for line in body.splitlines():
        heading = re.match(r"^##\s+(.+)$", line)
        if heading:
            if "\n".join(lines).strip():
                sections.append((topic, "\n".join(lines).strip()))
            topic, lines = heading.group(1).strip().lower(), []
        else:
            lines.append(line)
    if "\n".join(lines).strip():
        sections.append((topic, "\n".join(lines).strip()))
    return sections


def chunk_text(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Pack whole paragraphs (then sentences, if a paragraph is too long) into chunks."""
    pieces: list[str] = []
    for para in (p.strip() for p in text.split("\n\n") if p.strip()):
        if len(para) <= max_chars:
            pieces.append(para)
        else:
            pieces.extend(s.strip() for s in re.split(r"(?<=[.!?])\s+", para) if s.strip())
    chunks, current = [], ""
    for piece in pieces:
        if current and len(current) + 1 + len(piece) > max_chars:
            chunks.append(current)
            current = piece
        else:
            current = f"{current} {piece}".strip() if current else piece
    if current:
        chunks.append(current)
    return chunks


def build_chunks(docs_dir: Path) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(docs_dir.glob("*.md")):
        meta, body = parse_doc(path)
        for topic, text in split_sections(body, meta.get("topic", "general")):
            for i, piece in enumerate(chunk_text(text)):
                chunk_id = hashlib.sha1(f"{path.name}|{topic}|{i}".encode()).hexdigest()
                chunks.append(Chunk(
                    id=chunk_id,
                    text=piece,
                    metadata={
                        "title": meta["title"],
                        "crop": str(meta["crop"]),
                        "disease": str(meta.get("disease", "none")),
                        "topic": topic,
                        "language": meta["language"],
                        "source": meta["source"],
                        "source_url": meta["source_url"],
                        "source_file": path.name,
                        "date_added": date.today().isoformat(),
                    },
                ))
    return chunks


def ingest(chunks: list[Chunk], host: str, port: int, model: str) -> int:
    import chromadb
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    client = chromadb.HttpClient(host=host, port=port)
    collection = client.get_or_create_collection(
        COLLECTION,
        embedding_function=SentenceTransformerEmbeddingFunction(model_name=model),
        metadata={"description": "AgriSense agronomy knowledge base"},
    )
    collection.upsert(
        ids=[c.id for c in chunks],
        documents=[c.text for c in chunks],
        metadatas=[c.metadata for c in chunks],
    )
    return collection.count()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--docs", type=Path, default=Path(__file__).resolve().parent / "docs")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    chunks = build_chunks(args.docs)
    if args.dry_run:
        for c in chunks:
            print(f"[{c.metadata['source_file']} / {c.metadata['topic']}] {c.text[:90]}...")
        print(f"{len(chunks)} chunks")
        return
    total = ingest(chunks, args.host, args.port, args.model)
    print(f"Upserted {len(chunks)} chunks; collection '{COLLECTION}' now has {total}.")


if __name__ == "__main__":
    main()

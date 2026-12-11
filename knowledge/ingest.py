"""Loads the agronomy knowledge base into ChromaDB (spec 3.6, Phase 0).

Three kinds of input, all chunked, embedded with a free local
sentence-transformers model and upserted into "agri_knowledge" with metadata:

1. docs/*.md: curated notes with YAML front matter (title, crop, disease,
   language, source, source_url). Each "## <topic>" section is chunked.
2. Hugging Face Q&A datasets listed in sources.yaml (downloaded into
   <repo>/data/ by datasets/download_datasets.py). One chunk per Q&A pair.
3. Official PDFs listed in sources.yaml (e.g. the CIB&RC pesticide list).

Every chunk keeps source, source_url and license (spec N11). Datasets with a
non-commercial license are skipped unless --include-nc is given. Answers
that look like they contain chemical doses get may_contain_dose=true so the
app can show them with the label/official-guidance warning (spec N3).

Re-running is safe: chunk ids are stable, so chunks are updated, not duplicated.

Usage:
  python ingest.py --host localhost --port 8000            # docs + downloaded datasets/PDFs
  python ingest.py --docs-only --host localhost
  python ingest.py --dry-run                                # print counts, no ChromaDB or model needed
"""
from __future__ import annotations

import argparse
import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = HERE.parent / "data"
COLLECTION = "agri_knowledge"
BATCH = 500
DOSE_PATTERN = re.compile(
    r"\b\d+(\.\d+)?\s*(ml|g|gm|kg|l|litre|liter)s?\s*(/|per)\s*(l|litre|liter|acre|ha|hectare|tank)\b"
    r"|\b\d+(\.\d+)?\s*%\s*(ec|wp|sc|sl|wg|dp|gr)\b",
    re.IGNORECASE,
)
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


def may_contain_dose(text: str) -> bool:
    return bool(DOSE_PATTERN.search(text))


def read_table_files(folder: Path):
    """Reads every parquet/csv/json/jsonl file under a downloaded dataset folder."""
    import pandas as pd

    frames = []
    for path in sorted(folder.rglob("*")):
        if ".cache" in path.parts:
            continue
        suffix = path.suffix.lower()
        if suffix == ".parquet":
            frames.append(pd.read_parquet(path))
        elif suffix == ".csv":
            frames.append(pd.read_csv(path))
        elif suffix == ".jsonl":
            frames.append(pd.read_json(path, lines=True))
        elif suffix == ".json":
            try:
                frames.append(pd.read_json(path))
            except ValueError:
                frames.append(pd.read_json(path, lines=True))
    return pd.concat(frames, ignore_index=True) if frames else None


def dataset_chunks(spec: dict, data_dir: Path, max_rows: int | None = None) -> list[Chunk]:
    repo = spec["repo_id"]
    folder = data_dir / repo.replace("/", "__")
    if not folder.exists():
        print(f"  skip {repo}: not downloaded (python datasets/download_datasets.py --only {repo})")
        return []
    df = read_table_files(folder)
    if df is None or spec["question"] not in df or spec["answer"] not in df:
        print(f"  skip {repo}: expected columns {spec['question']!r}/{spec['answer']!r} not found")
        return []
    if max_rows:
        df = df.head(max_rows)
    url = f"https://huggingface.co/datasets/{repo}"
    chunks = []
    for i, row in enumerate(df.to_dict("records")):
        q, a = str(row[spec["question"]] or "").strip(), str(row[spec["answer"]] or "").strip()
        if not q or not a or a.lower() == "nan":
            continue
        raw_topic = str(row.get(spec.get("topic_column", ""), "") or spec.get("topic", "general_qa"))
        topic = spec.get("topic_map", {}).get(raw_topic, raw_topic) or "general_qa"
        text = f"Q: {q}\nA: {a}"
        chunks.append(Chunk(
            id=hashlib.sha1(f"{repo}|{i}|{q}".encode()).hexdigest(),
            text=text[:2000],
            metadata={
                "title": q[:200],
                "crop": str(row.get(spec.get("crop_column", ""), "") or spec.get("crop", "general")).lower(),
                "disease": str(row.get(spec.get("disease_column", ""), "") or "none").lower(),
                "topic": topic.lower(),
                "language": spec.get("language", "en"),
                "source": repo,
                "source_url": url,
                "license": spec["license"],
                "may_contain_dose": may_contain_dose(a),
                "date_added": date.today().isoformat(),
            },
        ))
    return chunks


def pdf_chunks(spec: dict, data_dir: Path) -> list[Chunk]:
    path = data_dir / spec["file"]
    if not path.exists():
        print(f"  skip {spec['file']}: not downloaded (datasets/download_datasets.py fetches it)")
        return []
    from pypdf import PdfReader

    chunks = []
    for page_no, page in enumerate(PdfReader(path).pages, start=1):
        text = re.sub(r"[ \t]+", " ", page.extract_text() or "").strip()
        for i, piece in enumerate(chunk_text(text)):
            chunks.append(Chunk(
                id=hashlib.sha1(f"{spec['file']}|{page_no}|{i}".encode()).hexdigest(),
                text=piece,
                metadata={
                    "title": spec["title"], "crop": spec.get("crop", "general"), "disease": "none",
                    "topic": spec.get("topic", "reference"), "language": "en",
                    "source": spec["source"], "source_url": spec["source_url"], "license": spec["license"],
                    "page": page_no, "official": bool(spec.get("official", False)),
                    "may_contain_dose": may_contain_dose(piece),
                    "date_added": date.today().isoformat(),
                },
            ))
    return chunks


def external_chunks(data_dir: Path, include_nc: bool, max_rows: int | None = None,
                    sources_file: Path = HERE / "sources.yaml") -> list[Chunk]:
    sources = yaml.safe_load(sources_file.read_text(encoding="utf-8"))
    chunks: list[Chunk] = []
    for spec in sources.get("datasets", []):
        if spec.get("nc") and not include_nc:
            print(f"  skip {spec['repo_id']}: non-commercial license (use --include-nc for the hackathon)")
            continue
        chunks += dataset_chunks(spec, data_dir, max_rows)
    for spec in sources.get("pdfs", []):
        chunks += pdf_chunks(spec, data_dir)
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
    for start in range(0, len(chunks), BATCH):
        batch = chunks[start:start + BATCH]
        collection.upsert(
            ids=[c.id for c in batch],
            documents=[c.text for c in batch],
            metadatas=[c.metadata for c in batch],
        )
    return collection.count()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--docs", type=Path, default=Path(__file__).resolve().parent / "docs")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--docs-only", action="store_true", help="Only the curated docs/ notes")
    parser.add_argument("--include-nc", action="store_true", help="Also load non-commercial datasets")
    parser.add_argument("--max-rows", type=int, help="Limit rows per dataset (quick tests)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    chunks = build_chunks(args.docs)
    if not args.docs_only:
        chunks += external_chunks(args.data_dir, args.include_nc, args.max_rows)
    if args.dry_run:
        by_source: dict[str, int] = {}
        for c in chunks:
            key = c.metadata.get("source_file") or c.metadata["source"]
            by_source[key] = by_source.get(key, 0) + 1
        for key, n in by_source.items():
            print(f"  {n:6d}  {key}")
        print(f"{len(chunks)} chunks")
        return
    total = ingest(chunks, args.host, args.port, args.model)
    print(f"Upserted {len(chunks)} chunks; collection '{COLLECTION}' now has {total}.")


if __name__ == "__main__":
    main()

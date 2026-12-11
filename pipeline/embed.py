"""Phase 3: embed every Phase 2 chunk with a free local model and load it into ChromaDB.

    python -m pipeline.embed                       # embed + upsert everything (local data/chroma)
    python -m pipeline.embed --rebuild             # drop the collections first, then rebuild from scratch
    python -m pipeline.embed --host localhost --port 8000   # the docker compose Chroma server instead
    python -m pipeline.embed --export-core         # deploy copy of the core chunks -> data/chroma_core (+ .zip)
    python -m pipeline.embed --only qa_crop_disease cibrc_pdf

English (and other Latin-script) chunks use all-MiniLM-L6-v2 -> collection `agri_knowledge`.
Indian-language chunks use paraphrase-multilingual-MiniLM-L12-v2 -> collection `agri_knowledge_indic`
(the two models have different vector spaces, so they cannot share one collection).
Vectors are cached in data/processed/embeddings/ so re-runs, rebuilds and the export skip re-embedding.
ChromaDB holds knowledge only: no sensor readings or prices (N11).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from .common import DATA_DIR

EN_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
INDIC_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
COLLECTIONS = {"en": ("agri_knowledge", EN_MODEL), "indic": ("agri_knowledge_indic", INDIC_MODEL)}
LATIN_LANGS = {"en", "sw"}
BATCH = 500           # spec: embed and upsert in batches of 500
META_FIELDS = ["parent_id", "chunk_no", "n_chunks", "crop", "disease", "topic", "language", "region", "source",
               "license", "may_contain_dose", "official", "page", "core"]

Embedder = Callable[[list[str]], np.ndarray]
_MODELS: dict[str, Embedder] = {}
DEVICE = "auto"   # auto -> NVIDIA GPU (CUDA) when torch can see one, else CPU
PROGRESS_EVERY = 5000
GPU_BATCH = 512   # fills a 6 GB laptop GPU with MiniLM in fp16; lower with --gpu-batch if it runs out of memory
ENCODE_BATCH = 32  # measured: 32 beats 64/128 on laptop CPUs


def _load(model_name: str):
    import os

    from sentence_transformers import SentenceTransformer

    import torch

    device = DEVICE
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(os.cpu_count() or 1)  # all logical threads: measured fastest on a Ryzen 7840HS
    print(f"    {model_name} on {device}" + (f" ({torch.cuda.get_device_name(0)})" if device == "cuda" else ""),
          flush=True)
    model = SentenceTransformer(model_name, device=device)
    if device == "cuda":
        model.half()  # fp16: about 2x faster on RTX cards; vectors are normalised, so quality is unchanged
    return model


def get_embedder(model_name: str) -> Embedder:
    """Loads a sentence-transformers model once (CPU is fine) and returns texts -> unit vectors."""
    if model_name not in _MODELS:
        model = _load(model_name)
        batch = GPU_BATCH if model.device.type == "cuda" else ENCODE_BATCH

        def encode(texts: list[str]) -> np.ndarray:
            parts, started = [], time.time()
            for i in range(0, len(texts), PROGRESS_EVERY):
                parts.append(model.encode(texts[i:i + PROGRESS_EVERY], batch_size=batch,
                                          normalize_embeddings=True, convert_to_numpy=True).astype(np.float32))
                done = min(i + PROGRESS_EVERY, len(texts))
                if len(texts) > PROGRESS_EVERY:
                    rate = done / max(time.time() - started, 1e-6)
                    print(f"    {done:,}/{len(texts):,} embedded, {rate:.0f}/s, "
                          f"about {(len(texts) - done) / rate / 60:.0f} min left", flush=True)
            return np.concatenate(parts) if parts else np.zeros((0, 384), dtype=np.float32)

        _MODELS[model_name] = encode
    return _MODELS[model_name]


def lang_group(language) -> str:
    return "en" if not isinstance(language, str) or language in LATIN_LANGS else "indic"


def chroma_client(path: Path | None, host: str | None, port: int):
    import chromadb

    if host:
        return chromadb.HttpClient(host=host, port=port)
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


def get_collection(client, group: str, rebuilt: set[str], rebuild: bool):
    name, model = COLLECTIONS[group]
    if rebuild and name not in rebuilt:
        try:
            client.delete_collection(name)
        except Exception:  # not there yet
            pass
        rebuilt.add(name)
    return client.get_or_create_collection(
        name=name,
        configuration={"hnsw": {"space": "cosine"}},
        metadata={"embedding_model": model, "embedded_on": date.today().isoformat(),
                  "dimensions": 384, "phase": "P3", "content": "knowledge chunks only (N11)"},
        embedding_function=None,
    )


def metadata(rec: dict, source_file: str) -> dict:
    """Chroma metadata accepts str/int/float/bool only, so missing values are left out."""
    out = {"source_file": source_file}
    for key in META_FIELDS:
        value = rec.get(key)
        if value is None or (isinstance(value, float) and np.isnan(value)):
            continue
        if isinstance(value, (np.integer,)):
            value = int(value)
        elif isinstance(value, (np.floating,)):
            value = float(value)
        elif isinstance(value, (np.bool_,)):
            value = bool(value)
        out[key] = value
    return out


# --- vector cache ------------------------------------------------------------------------------


def cache_paths(cache_dir: Path, source: str, group: str) -> tuple[Path, Path]:
    return cache_dir / f"{source}__{group}.npy", cache_dir / f"{source}__{group}.ids.parquet"


def cached_vectors(cache_dir: Path, source: str, group: str, ids: list[str], model: str) -> np.ndarray | None:
    vec_path, id_path = cache_paths(cache_dir, source, group)
    if not (vec_path.exists() and id_path.exists()):
        return None
    meta = pd.read_parquet(id_path)
    if meta["chunk_id"].tolist() != ids or meta["model"].iloc[0] != model:
        return None
    return np.load(vec_path)


def save_vectors(cache_dir: Path, source: str, group: str, ids: list[str], model: str, vectors: np.ndarray) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    vec_path, id_path = cache_paths(cache_dir, source, group)
    np.save(vec_path, vectors)
    pd.DataFrame({"chunk_id": ids, "model": model}).to_parquet(id_path, index=False)


# --- main work -----------------------------------------------------------------------------------


SLICE = 20_000


def embed_in_slices(cache_dir: Path, source: str, group: str, ids: list[str], texts: list[str],
                    model: str) -> np.ndarray:
    """Embeds 20k chunks at a time and saves each slice, so a stopped run resumes mid-source."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    for k, start in enumerate(range(0, len(ids), SLICE)):
        slice_ids = ids[start:start + SLICE]
        key = hashlib.sha1(("|".join(slice_ids) + model).encode()).hexdigest()[:12]
        path = cache_dir / f"{source}__{group}.slice{k:03d}.{key}.npy"
        if path.exists():
            parts.append(np.load(path))
            print(f"    slice {k + 1}: reused from cache", flush=True)
            continue
        vecs = get_embedder(model)(texts[start:start + SLICE])
        np.save(path, vecs)
        parts.append(vecs)
        print(f"    slice {k + 1}/{(len(ids) + SLICE - 1) // SLICE} saved "
              f"({min(start + SLICE, len(ids)):,}/{len(ids):,})", flush=True)
    return np.concatenate(parts) if parts else np.zeros((0, 384), dtype=np.float32)


def chunk_files(chunks_dir: Path, only: list[str] | None) -> list[Path]:
    files = [p for p in sorted(chunks_dir.glob("*.parquet")) if p.name != "chunks_core.parquet"]
    return [p for p in files if not only or p.stem in only]


def embed_source(path: Path, cache_dir: Path, client, rebuilt: set[str], rebuild: bool,
                 max_rows: int | None) -> dict:
    df = pd.read_parquet(path)
    if max_rows:
        df = df.head(max_rows)
    df["group"] = df["language"].map(lang_group)
    stats = {"source": path.stem, "chunks": len(df)}
    for group, part in df.groupby("group"):
        name, model = COLLECTIONS[group]
        ids = part["chunk_id"].tolist()
        started = time.time()
        vectors = cached_vectors(cache_dir, path.stem, group, ids, model)
        cached = vectors is not None
        if not cached:
            vectors = embed_in_slices(cache_dir, path.stem, group, ids, part["text"].tolist(), model)
            save_vectors(cache_dir, path.stem, group, ids, model, vectors)
            for f in cache_dir.glob(f"{path.stem}__{group}.slice*"):
                f.unlink()
        embed_s = time.time() - started
        if client is not None:
            coll = get_collection(client, group, rebuilt, rebuild)
            records = part.to_dict("records")
            for i in range(0, len(part), BATCH):
                batch = records[i:i + BATCH]
                coll.upsert(ids=ids[i:i + BATCH], embeddings=vectors[i:i + BATCH].tolist(),
                            documents=[r["text"] for r in batch],
                            metadatas=[metadata(r, path.name) for r in batch])
        stats[group] = {"collection": name, "chunks": len(part), "cached": cached,
                        "embed_seconds": round(embed_s, 1),
                        "chunks_per_second": round(len(part) / embed_s, 1) if embed_s and not cached else None}
    return stats


def export_core(chunks_dir: Path, cache_dir: Path, out: Path) -> dict:
    """A small Chroma copy with only core chunks (Phase 9 deploy), built from cached vectors, no re-embedding."""
    if out.exists():
        shutil.rmtree(out)
    client = chroma_client(out, None, 0)
    rebuilt: set[str] = set()
    counts = {"agri_knowledge": 0, "agri_knowledge_indic": 0}
    for path in chunk_files(chunks_dir, None):
        df = pd.read_parquet(path)
        df["group"] = df["language"].map(lang_group)
        for group, part in df.groupby("group"):
            name, model = COLLECTIONS[group]
            vectors = cached_vectors(cache_dir, path.stem, group, part["chunk_id"].tolist(), model)
            if vectors is None:
                raise SystemExit(f"{path.stem}/{group}: no cached vectors, run python -m pipeline.embed first")
            mask = part["core"].to_numpy(dtype=bool)
            core, core_vecs = part[mask], vectors[mask]
            if core.empty:
                continue
            coll = get_collection(client, group, rebuilt, False)
            records = core.to_dict("records")
            ids = core["chunk_id"].tolist()
            for i in range(0, len(core), BATCH):
                batch = records[i:i + BATCH]
                coll.upsert(ids=ids[i:i + BATCH], embeddings=core_vecs[i:i + BATCH].tolist(),
                            documents=[r["text"] for r in batch], metadatas=[metadata(r, path.name) for r in batch])
            counts[name] += len(core)
    archive = shutil.make_archive(str(out), "zip", root_dir=out)
    size_mb = sum(p.stat().st_size for p in out.rglob("*") if p.is_file()) / 1e6
    return {"counts": counts, "folder": str(out), "zip": archive, "size_mb": round(size_mb, 1)}


def verify_counts(client, chunks_dir: Path, only: list[str] | None) -> dict:
    expected = {"agri_knowledge": 0, "agri_knowledge_indic": 0}
    for path in chunk_files(chunks_dir, only):
        langs = pd.read_parquet(path, columns=["language"])["language"].map(lang_group)
        for group, n in langs.value_counts().items():
            expected[COLLECTIONS[group][0]] += int(n)
    actual = {}
    for name in expected:
        try:
            actual[name] = client.get_collection(name).count()
        except Exception:
            actual[name] = 0
    return {"expected": expected, "actual": actual, "match": expected == actual}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--chroma-path", type=Path, help="local Chroma folder (default data/chroma)")
    ap.add_argument("--host")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--rebuild", action="store_true", help="delete the collections and rebuild from scratch")
    ap.add_argument("--export-core", action="store_true", help="write data/chroma_core (+ .zip) for hosting")
    ap.add_argument("--max-rows", type=int)
    ap.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto",
                    help="cuda needs the CUDA build of torch (see docs/implementation.md, Phase 3); "
                         "set CUDA_VISIBLE_DEVICES to pick a GPU")
    ap.add_argument("--gpu-batch", type=int, default=GPU_BATCH)
    args = ap.parse_args(argv)
    global DEVICE, GPU_BATCH
    DEVICE = args.device
    GPU_BATCH = args.gpu_batch

    chunks_dir = args.data_dir / "processed" / "chunks"
    cache_dir = args.data_dir / "processed" / "embeddings"
    if args.export_core:
        result = export_core(chunks_dir, cache_dir, args.data_dir / "chroma_core")
        print(json.dumps(result, indent=1))
        return 0

    files = chunk_files(chunks_dir, args.only)
    if not files:
        print(f"No chunk files in {chunks_dir}: run python -m pipeline.chunk first")
        return 1
    client = chroma_client(args.chroma_path or args.data_dir / "chroma", args.host, args.port)
    rebuilt: set[str] = set()
    started = time.time()
    report = []
    for path in files:
        print(f"{path.stem}: embedding…", flush=True)
        t = time.time()
        stats = embed_source(path, cache_dir, client, rebuilt, args.rebuild, args.max_rows)
        report.append(stats)
        print(f"{path.stem:18} chunks={stats['chunks']:>8,}  {time.time() - t:7.1f}s", flush=True)
    total = time.time() - started
    check = verify_counts(client, chunks_dir, None) if not args.max_rows else None
    summary = {"seconds": round(total, 1), "sources": report, "count_check": check, "device": DEVICE}
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "_embed_report.json").write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
    print(f"\nDone in {total / 60:.1f} min (device: {DEVICE}).")
    if check:
        print(f"Collection counts {check['actual']} vs chunks {check['expected']}: "
              f"{'MATCH' if check['match'] else 'MISMATCH'}")
        return 0 if check["match"] or args.only else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

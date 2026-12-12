"""Phase 4 knowledge search over ChromaDB (collections built by pipeline/embed.py).

- The question is embedded with the same model as its collection (English or Indic script).
- Filtered by crop (the plot's crop + "general"), and optionally disease and topic, then topped up
  with unfiltered matches so crop-less chunks are still found.
- Below the relevance threshold the answer is "not found" instead of weak matches.
- Treatment questions put official sources and organic options first (G5).
- Every result carries its source and a URL.
"""
from __future__ import annotations

import re
import threading
import time
from collections.abc import Callable
from functools import lru_cache

from app.config import get_settings
from app.services.agronomy import crop_id
from app.services.rules import load_rules

Embedder = Callable[[list[str]], list[list[float]]]

_INDIC = re.compile(r"[؀-ۿऀ-෿]")
_HF_REPO = re.compile(r"^[\w.-]+/[\w.-]+$")
_embedders: dict[str, Embedder] = {}
_client = None
_lock = threading.Lock()


def warm_up() -> None:
    """Loads the models and pages the index in, so the first real question is fast."""
    try:
        search("tomato leaf spots", crop="Tomato")
        search("धान की खेती")
    except Exception as exc:  # knowledge base missing: the API still runs
        import logging

        logging.getLogger(__name__).warning("Knowledge warm-up skipped: %s", exc)


def set_embedder(model: str, fn: Embedder | None) -> None:
    """Tests inject a fake embedder; None removes it."""
    if fn is None:
        _embedders.pop(model, None)
    else:
        _embedders[model] = fn


def set_client(client) -> None:
    global _client
    _client = client


def get_embedder(model: str) -> Embedder:
    with _lock:
        if model not in _embedders:
            from sentence_transformers import SentenceTransformer  # heavy, so imported on first use

            st = SentenceTransformer(model, device=_device())

            def encode(texts: list[str]) -> list[list[float]]:
                return st.encode(texts, normalize_embeddings=True, convert_to_numpy=True).tolist()

            _embedders[model] = encode
        return _embedders[model]


def _device() -> str:
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:  # pragma: no cover
        return "cpu"


def get_client():
    global _client
    with _lock:
        if _client is None:
            import chromadb

            s = get_settings()
            if s.chroma_path:
                _client = chromadb.PersistentClient(path=str(s.chroma_path))
            else:
                _client = chromadb.HttpClient(host=s.chroma_host, port=s.chroma_port)
        return _client


@lru_cache
def _source_urls() -> dict[str, str]:
    return load_rules("knowledge_sources").get("urls", {})


def source_url(source: str | None) -> str | None:
    """Known source -> URL; Hugging Face repo ids -> dataset page. Joined repo lists use the first."""
    if not source:
        return None
    if source in _source_urls():
        return _source_urls()[source]
    first = source.split(",")[0].strip()
    if _HF_REPO.match(first):
        return f"https://huggingface.co/datasets/{first}"
    return None


def language_group(text: str) -> str:
    return "indic" if _INDIC.search(text) else "en"


def is_treatment_question(question: str) -> bool:
    low = question.lower()
    return any(re.search(rf"\b{re.escape(w)}", low) for w in load_rules("retrieval")["treatment_words"])


def is_organic(text: str) -> bool:
    low = text.lower()
    return any(w in low for w in load_rules("retrieval")["organic_words"])


def is_farming_question(question: str) -> bool:
    low = question.lower()
    return any(re.search(rf"\b{re.escape(w.lower())}", low) for w in load_rules("retrieval")["domain_words"])


def _not_found(question: str, collection: str, crop_key: str | None, message: str, started: float) -> dict:
    return {"question": question, "found": False, "collection": collection, "crop": crop_key,
            "treatment_question": False, "results": [], "message": message,
            "took_ms": round((time.perf_counter() - started) * 1000, 1)}


def _where(*conditions: dict | None) -> dict | None:
    conds = [c for c in conditions if c]
    if not conds:
        return None
    return conds[0] if len(conds) == 1 else {"$and": conds}


def search(question: str, crop: str | None = None, disease: str | None = None, topic: str | None = None,
           k: int | None = None) -> dict:
    cfg = load_rules("retrieval")
    k = k or cfg["top_k"]
    started = time.perf_counter()
    group = language_group(question)
    coll_cfg = cfg["collections"][group]
    crop_key = crop_id(crop) if crop else None
    if group == "en" and not crop_key and not is_farming_question(question):
        return _not_found(question, coll_cfg["name"], crop_key,
                          "This does not look like a farming question. Please ask about crops, soil, water, "
                          "pests, diseases, weather or markets.", started)
    vector = get_embedder(coll_cfg["model"])([question])[0]
    collection = get_client().get_collection(coll_cfg["name"])

    excluded = set(cfg.get("exclude_sources") or [])
    narrow = _where({"crop": {"$in": [crop_key, "general"]}} if crop_key else None,
                    {"disease": disease} if disease else None,
                    {"topic": topic} if topic else None)
    queries = [narrow]
    if narrow is not None:
        queries.append(None)  # top up with chunks that have no crop / disease tag

    hits: dict[str, dict] = {}
    for where in queries:
        res = collection.query(query_embeddings=[vector], n_results=cfg["candidates"], where=where,
                               include=["documents", "metadatas", "distances"])
        for cid, doc, meta, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]):
            if cid not in hits and (meta or {}).get("source") not in excluded:
                hits[cid] = {"chunk_id": cid, "text": doc, "meta": meta or {}, "score": 1.0 - dist}

    treatment = is_treatment_question(question)
    boosts = cfg["boosts"]
    results = []
    for h in hits.values():
        if h["score"] < cfg["min_score"]:
            continue
        meta, rank_score, reasons = h["meta"], h["score"], []
        organic = is_organic(h["text"])
        if crop_key and meta.get("crop") == crop_key:
            rank_score += boosts["crop_match"]
            reasons.append("crop match")
        elif crop_key and meta.get("crop") not in (None, "general"):
            rank_score += boosts["crop_mismatch"]
        if treatment and meta.get("official"):
            rank_score += boosts["official"]
            reasons.append("official source")
        if treatment and organic:
            rank_score += boosts["organic"]
            reasons.append("organic option")
        source = meta.get("source") or meta.get("source_file")
        if not source:  # N11: never show knowledge text without naming its source
            continue
        results.append({
            "chunk_id": h["chunk_id"], "text": h["text"], "score": round(h["score"], 4),
            "rank_score": round(rank_score, 4), "boosted_for": reasons,
            "source": source, "url": source_url(meta.get("source")), "license": meta.get("license"),
            "crop": meta.get("crop"), "disease": meta.get("disease"), "topic": meta.get("topic"),
            "language": meta.get("language"), "official": bool(meta.get("official", False)), "organic": organic,
            "may_contain_dose": bool(meta.get("may_contain_dose", False)), "page": meta.get("page"),
        })
    results.sort(key=lambda r: r["rank_score"], reverse=True)
    results = results[:k]
    took = (time.perf_counter() - started) * 1000
    out = {"question": question, "found": bool(results), "collection": coll_cfg["name"], "crop": crop_key,
           "treatment_question": treatment, "results": results, "took_ms": round(took, 1)}
    if not results:
        out["message"] = ("No matching knowledge found for this question. Please ask a local agriculture officer "
                          "or Krishi Vigyan Kendra (KVK).")
    if any(r["may_contain_dose"] for r in results):
        out["dose_note"] = "Some results mention doses: follow the product label or official guidance only (N3)."
    return out

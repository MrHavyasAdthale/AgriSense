"""Phase 3 exit check: hand-written questions must each find a relevant chunk in the top 5.

    python -m pipeline.eval_retrieval                 # local data/chroma
    python -m pipeline.eval_retrieval --chroma-path data/chroma_core   # the deploy copy

Writes data/processed/embeddings/_eval_report.md. Exit code 1 if any English question fails.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

from .common import DATA_DIR, HERE
from . import embed
from .embed import COLLECTIONS, chroma_client, get_embedder

TOP_K = 5


def relevant(text: str, all_of: list[list[str]]) -> bool:
    low = text.lower()
    return all(any(word.lower() in low for word in group) for group in all_of)


def evaluate(client, questions: list[dict]) -> list[dict]:
    models = {name: model for name, model in COLLECTIONS.values()}
    results = []
    for item in questions:
        name = item.get("collection", "agri_knowledge")
        vector = get_embedder(models[name])([item["q"]])[0].tolist()
        hits = client.get_collection(name).query(query_embeddings=[vector], n_results=TOP_K,
                                                 include=["documents", "metadatas", "distances"])
        docs = hits["documents"][0]
        rank = next((i + 1 for i, d in enumerate(docs) if relevant(d, item["all_of"])), None)
        best = docs[rank - 1] if rank else (docs[0] if docs else "")
        meta = hits["metadatas"][0][rank - 1] if rank else (hits["metadatas"][0][0] if docs else {})
        results.append({"q": item["q"], "collection": name, "rank": rank, "passed": rank is not None,
                        "source": meta.get("source_file"), "text": best[:220].replace("\n", " ")})
    return results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--chroma-path", type=Path)
    ap.add_argument("--host")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--questions", type=Path, default=HERE / "eval_questions.yaml")
    ap.add_argument("--backend", choices=["torch", "onnx", "onnx-int8"], default="torch")
    args = ap.parse_args(argv)
    embed.BACKEND = args.backend
    questions = yaml.safe_load(args.questions.read_text(encoding="utf-8"))
    client = chroma_client(args.chroma_path or args.data_dir / "chroma", args.host, args.port)
    results = evaluate(client, questions)
    english = [r for r in results if r["collection"] == "agri_knowledge"]
    passed = sum(r["passed"] for r in english)
    lines = [f"# Phase 3 retrieval check: {passed} of {len(english)} English questions pass (top {TOP_K})", "",
             "| # | Question | Collection | Rank | Source | Best chunk |", "|---|---|---|---:|---|---|"]
    for i, r in enumerate(results, 1):
        lines.append(f"| {i} | {r['q']} | {r['collection']} | {r['rank'] or 'FAIL'} | {r['source']} | "
                     f"{r['text'].replace('|', '/')} |")
    out = args.data_dir / "processed" / "embeddings" / "_eval_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for r in results:
        print(f"[{'PASS' if r['passed'] else 'FAIL'}] rank={r['rank']} {r['q']}")
    print(f"\n{passed}/{len(english)} English questions pass. Report: {out}")
    return 0 if passed == len(english) else 1


if __name__ == "__main__":
    sys.exit(main())

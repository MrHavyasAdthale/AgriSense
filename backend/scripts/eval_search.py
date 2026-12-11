"""Phase 4 exit check for /api/knowledge/search, run against the real ChromaDB and models.

    python -m scripts.eval_search --chroma-path ../data/chroma          # full index
    python -m scripts.eval_search --chroma-path ../data/chroma_core     # deploy copy

Checks: hit rate of the test questions in the top 5 (target >= 80%), single-question latency
(target < 500 ms, model already loaded), every result has source + URL, and that off-topic
questions return "not found". Writes data/processed/retrieval/_search_eval_report.md.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
OFF_TOPIC = ["who won the cricket world cup in 2011", "best smartphone under 20000 rupees",
             "how to bake a chocolate cake", "python list comprehension syntax"]
CROP_QUESTIONS = [("Tomato", "leaves have brown spots, what should I do"), ("Paddy", "how to control stem borer"),
                  ("Chilli", "flowers are dropping"), ("Cotton", "how much fertilizer at flowering"),
                  ("Maize", "fall armyworm control")]


def relevant(text: str, all_of: list[list[str]]) -> bool:
    low = text.lower()
    return all(any(w.lower() in low for w in group) for group in all_of)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chroma-path", type=Path, default=REPO / "data" / "chroma")
    ap.add_argument("--questions", type=Path, default=REPO / "pipeline" / "eval_questions.yaml")
    ap.add_argument("--out", type=Path, default=REPO / "data" / "processed" / "retrieval" / "_search_eval_report.md")
    args = ap.parse_args(argv)

    from app.config import get_settings
    from app.services import knowledge

    get_settings().chroma_path = args.chroma_path
    cfg_k = 5
    questions = yaml.safe_load(args.questions.read_text(encoding="utf-8"))

    t0 = time.perf_counter()
    knowledge.search("warm up: tomato leaf spots")           # loads the English model and opens Chroma
    knowledge.search("धान की खेती")                           # loads the Indic model
    load_s = time.perf_counter() - t0

    rows, latencies, missing_url = [], [], 0
    for item in questions:
        t = time.perf_counter()
        res = knowledge.search(item["q"], k=cfg_k)
        latencies.append((time.perf_counter() - t) * 1000)
        docs = res["results"]
        missing_url += sum(1 for r in docs if not (r["source"] and r["url"]))
        rank = next((i + 1 for i, r in enumerate(docs) if relevant(r["text"], item["all_of"])), None)
        rows.append({"q": item["q"], "collection": res["collection"], "rank": rank, "found": res["found"],
                     "top_score": docs[0]["score"] if docs else None,
                     "source": docs[(rank or 1) - 1]["source"] if docs else None,
                     "url": docs[(rank or 1) - 1]["url"] if docs else None})
    off = []
    for q in OFF_TOPIC:
        t = time.perf_counter()
        res = knowledge.search(q, k=cfg_k)
        latencies.append((time.perf_counter() - t) * 1000)
        off.append({"q": q, "found": res["found"], "top_score": res["results"][0]["score"] if res["results"] else None})

    # The app usually searches with the plot's crop as a filter: time those too.
    crop_rows = []
    for crop, q in CROP_QUESTIONS:
        t = time.perf_counter()
        res = knowledge.search(q, crop=crop, k=cfg_k)
        ms = (time.perf_counter() - t) * 1000
        latencies.append(ms)
        missing_url += sum(1 for r in res["results"] if not (r["source"] and r["url"]))
        crop_rows.append({"crop": crop, "q": q, "ms": ms, "n": len(res["results"]),
                          "crop_hits": sum(r["crop"] == res["crop"] for r in res["results"])})

    english = [r for r in rows if r["collection"] == "agri_knowledge"]
    hits = sum(r["rank"] is not None for r in english)
    rate = hits / len(english) if english else 0
    p50, p95 = statistics.median(latencies), sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]
    rejected = sum(not o["found"] for o in off)
    checks = [
        (f"Hit rate in top 5: {hits}/{len(english)} English = {rate:.0%} (target >= 80%)", rate >= 0.8),
        (f"Latency per question: median {p50:.0f} ms, p95 {p95:.0f} ms, max {max(latencies):.0f} ms "
         f"(target < 500 ms; model load {load_s:.1f} s once)", max(latencies) < 500),
        (f"Results missing source or URL: {missing_url} (target 0)", missing_url == 0),
        (f"Off-topic questions answered 'not found': {rejected}/{len(off)}", rejected == len(off)),
    ]
    lines = [f"# Phase 4 search check ({args.chroma_path.name})", ""]
    lines += [f"- {'PASS' if ok else 'FAIL'}: {text}" for text, ok in checks]
    lines += ["", "| # | Question | Collection | Rank | Top score | Source | URL |", "|---|---|---|---:|---:|---|---|"]
    for i, r in enumerate(rows, 1):
        lines.append(f"| {i} | {r['q']} | {r['collection']} | {r['rank'] or 'FAIL'} | {r['top_score']} | "
                     f"{r['source']} | {r['url']} |")
    lines += ["", "| Crop filter | Question | ms | Results | Crop-tagged results |", "|---|---|---:|---:|---:|"]
    lines += [f"| {c['crop']} | {c['q']} | {c['ms']:.0f} | {c['n']} | {c['crop_hits']} |" for c in crop_rows]
    lines += ["", "| Off-topic question | Found | Top score |", "|---|---|---:|"]
    lines += [f"| {o['q']} | {o['found']} | {o['top_score']} |" for o in off]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"\nReport: {args.out}")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main())

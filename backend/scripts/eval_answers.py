"""Phase 5 exit check: real Groq answers from the real knowledge base.

    python -m scripts.eval_answers --chroma-path ../data/chroma_core     (GROQ_API_KEY in .env)

Checks: every shown answer cites a retrieved source (uncited ones are rejected), the app still shows
sourced chunks with the key removed and when Groq returns 429, and average tokens per answer < 2,500.
Uses a throwaway SQLite database for the cache and token log, so it needs no Postgres.
Free tier is 8K tokens/minute, so questions are spaced out (--sleep).
Writes data/processed/retrieval/_answer_eval_report.md.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

import httpx
import yaml
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

REPO = Path(__file__).resolve().parents[2]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--chroma-path", type=Path, default=REPO / "data" / "chroma_core")
    ap.add_argument("--questions", type=Path, default=REPO / "pipeline" / "eval_questions.yaml")
    ap.add_argument("--limit", type=int, default=0, help="only the first N questions")
    ap.add_argument("--sleep", type=float, default=15.0, help="seconds between Groq calls (8K TPM free tier)")
    ap.add_argument("--out", type=Path, default=REPO / "data" / "processed" / "retrieval" / "_answer_eval_report.md")
    args = ap.parse_args(argv)

    from app.config import get_settings
    from app.models import AnswerCache, LlmUsage
    from app.services import generation, knowledge

    settings = get_settings()
    settings.chroma_path = args.chroma_path
    if settings.groq_api_key is None:
        print("GROQ_API_KEY is not set in backend/.env or the environment.")
        return 2
    engine = create_engine("sqlite://")
    AnswerCache.__table__.create(engine)
    LlmUsage.__table__.create(engine)
    questions = yaml.safe_load(args.questions.read_text(encoding="utf-8"))
    if args.limit:
        questions = questions[: args.limit]
    knowledge.warm_up()

    rows = []
    with Session(engine) as db:
        for i, item in enumerate(questions):
            if i:
                time.sleep(args.sleep)
            res = generation.answer(db, knowledge.search(item["q"]))
            rows.append({"q": item["q"], "mode": res["mode"], "reason": res.get("fallback_reason"),
                         "cited": res.get("cited", []), "tokens": res.get("tokens", 0), "language": res["language"],
                         "answer": res.get("answer") or res.get("message") or "",
                         "sources": [f"[{s['n']}] {s['source']} {s['url']}" for s in res.get("sources", [])]})
            print(f"[{res['mode']}{' ' + res['fallback_reason'] if res.get('fallback_reason') else ''}] "
                  f"tokens={res.get('tokens', 0)} cited={res.get('cited')} {item['q']}", flush=True)

        # Fallback 1: key removed (cache cleared first, or the cached answer would be returned)
        db.query(AnswerCache).delete()
        probe = knowledge.search("how to control whitefly in chilli")
        key = settings.groq_api_key
        settings.groq_api_key = None
        no_key = generation.answer(db, probe, language="en", plot_text="")
        settings.groq_api_key = key
        # Fallback 2: Groq answers 429 twice (simulated)
        generation.set_transport(httpx.MockTransport(
            lambda r: httpx.Response(429, json={"error": "rate"}, headers={"retry-after": "0"})))
        db.query(AnswerCache).delete()
        rate = generation.answer(db, probe, language="en", plot_text="")
        generation.set_transport(None)

    generated = [r for r in rows if r["mode"] == "generated"]
    uncited_shown = [r for r in generated if not r["cited"]]
    tokens = [r["tokens"] for r in generated if r["tokens"]]
    avg = statistics.mean(tokens) if tokens else 0
    fb_ok = all(x["mode"] == "sources_only" and x["chunks"] and all(c["source"] and c["url"] for c in x["chunks"])
                for x in (no_key, rate))
    checks = [
        (f"Generated answers shown: {len(generated)}/{len(rows)}; shown without a source: {len(uncited_shown)} "
         f"(rejected for no source: {sum(r['reason'] == 'rejected_no_source' for r in rows)})", not uncited_shown),
        (f"Fallback with key removed: {no_key['mode']} ({len(no_key['chunks'])} sourced chunks); with 429: "
         f"{rate['mode']} ({len(rate['chunks'])} sourced chunks)", fb_ok),
        (f"Average tokens per answer: {avg:.0f} (max {max(tokens, default=0)}; target < 2,500)",
         bool(tokens) and avg < 2500),
    ]
    lines = ["# Phase 5 answer check (Groq)", ""] + [f"- {'PASS' if ok else 'FAIL'}: {t}" for t, ok in checks]
    lines += ["", "| # | Question | Mode | Cited | Tokens |", "|---|---|---|---|---:|"]
    lines += [f"| {i} | {r['q']} | {r['mode']}{' (' + r['reason'] + ')' if r['reason'] else ''} | {r['cited']} | "
              f"{r['tokens']} |" for i, r in enumerate(rows, 1)]
    for r in rows[:2] + [r for r in rows if r["language"] != "en"][:1]:
        lines += ["", f"## {r['q']}", "", r["answer"], "", "Sources:"] + [f"- {s}" for s in r["sources"]]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:6]))
    print(f"\nReport: {args.out}")
    return 0 if all(ok for _, ok in checks) else 1


if __name__ == "__main__":
    sys.exit(main())

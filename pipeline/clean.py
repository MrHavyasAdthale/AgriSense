"""Phase 1 CLI: load every downloaded dataset, clean it, save to data/processed/.

    python -m pipeline.clean                 # all datasets that are downloaded
    python -m pipeline.clean --only qa_kcc   # one cleaner
    python -m pipeline.clean --max-rows 50000  # quick run

Writes data/processed/<name>.parquet plus _report.json and _report.md
(row counts in/out, drop reasons, 3-5 sample rows per dataset).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
from dataclasses import asdict
from pathlib import Path

from .cleaners import SPECS, Options
from .common import DATA_DIR, CleanResult, dataset_dir

FLAG_NOTES = {
    "nc": "non-commercial license: hackathon/demo use only",
    "nd": "no-derivatives license: only summary statistics saved, never share modified copies",
    "not-stated": "license not stated: do not use in the app until the owner confirms",
    "gated": "gated on Hugging Face: accept the terms before downloading",
}


def run(data_dir: Path, out_dir: Path, only: list[str] | None, opts: Options) -> list[CleanResult]:
    results = []
    for spec in SPECS:
        if only and spec.name not in only:
            continue
        folders = [data_dir / dataset_dir(r).name for r in spec.repos]
        present = [f for f in folders if f.exists()]
        r = CleanResult(spec.name, ", ".join(spec.repos), spec.license)
        for flag in filter(None, (f.strip() for f in spec.flag.split(","))):
            r.notes.append(FLAG_NOTES[flag])
        started = time.time()
        if not present:
            r.status = "skipped"
            r.notes.insert(0, "not downloaded")
        else:
            try:
                spec.fn(present, out_dir, r, opts)
                if r.rows_in == 0:
                    r.status = "skipped"
                    r.notes.insert(0, "no table files found")
            except Exception as exc:  # keep going, report it
                r.status = "failed"
                r.notes.insert(0, f"{type(exc).__name__}: {exc}")
                traceback.print_exc()
        print(f"[{r.status:7}] {spec.name:24} in={r.rows_in:>12,} out={r.rows_out:>12,} "
              f"({time.time() - started:.1f}s)", flush=True)
        results.append(r)
    return results


def write_report(results: list[CleanResult], out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "_report.json").write_text(json.dumps([asdict(r) for r in results], indent=2, default=str),
                                          encoding="utf-8")
    lines = ["# Phase 1 cleaning report", "",
             "| Dataset | Status | Rows in | Rows out | Dropped | Notes |", "|---|---|---:|---:|---|---|"]
    for r in results:
        dropped = "; ".join(f"{k}: {v:,}" for k, v in r.dropped.items()) or "-"
        lines.append(f"| {r.name} | {r.status} | {r.rows_in:,} | {r.rows_out:,} | {dropped} | "
                     f"{'; '.join(r.notes) or '-'} |")
    for r in results:
        if not r.samples:
            continue
        cols = list(r.samples[0].keys())
        lines += ["", f"## {r.name}", "", f"Source: {r.source} ({r.license})", "",
                  "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for row in r.samples:
            lines.append("| " + " | ".join(str(row.get(c, "")).replace("|", "/").replace("\n", " ")
                                            for c in cols) + " |")
    path = out_dir / "_report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--only", nargs="*", help="cleaner names, e.g. crop_recommendation qa_kcc")
    ap.add_argument("--max-rows", type=int, help="cap rows read per dataset (quick runs)")
    ap.add_argument("--list", action="store_true", help="list cleaners and exit")
    args = ap.parse_args(argv)
    if args.list:
        for s in SPECS:
            print(f"{s.name:24} {s.license:24} {', '.join(s.repos)}")
        return 0
    out_dir = args.out_dir or args.data_dir / "processed"
    results = run(args.data_dir, out_dir, args.only, Options(max_rows=args.max_rows))
    report = write_report(results, out_dir)
    print(f"\nReport: {report}")
    return 1 if any(r.status == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())

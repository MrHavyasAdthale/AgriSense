# data/

Everything in this folder except this README is git-ignored.

- `data/<owner>__<dataset>/`: raw downloads from `datasets/download_datasets.py`
- `data/reference_docs/`: official PDFs (CIB&RC, ICAR)
- `data/processed/`: cleaned outputs from Phase 1 (`python -m pipeline.clean`)

## Phase 1: clean the downloaded data

```
python datasets/download_datasets.py small      # or: gated / images / large / all (add --sample for one file per big repo)
python -m pipeline.clean                        # cleans whatever is downloaded
```

Output goes to `data/processed/<name>.parquet`, with `_report.md` and `_report.json`
(rows in/out, why rows were dropped, 3-5 sample rows). `python -m pipeline.clean --list`
shows the cleaners; `--max-rows 50000` does a quick run.

"""Download the AgriSense datasets listed in manifest.csv into <repo>/data/.

Nothing downloaded here is committed: /data/ is git-ignored.

Usage (from the repo root or this folder):
    pip install -U huggingface_hub
    python download_datasets.py                 # small group only (~750 MB)
    python download_datasets.py small gated     # add login-gated sets
    python download_datasets.py images          # PlantVillage + pest images (~14 GB)
    python download_datasets.py all             # everything (~40 GB)
    python download_datasets.py --list          # show what is in each group
    python download_datasets.py --only KisanVaani/agriculture-qa-english-only ixrbhii/crop-disease-qa

Gated datasets: open each one's Hugging Face page, click "Agree and access",
then run `hf auth login` (or set HF_TOKEN) before downloading.
Files go to <repo>/data/<owner>__<name>/. Re-running skips files already downloaded.
"""
import csv
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"

# Official reference documents (not on Hugging Face).
DOCS = {
    "CIBRC_major_uses_of_pesticides_2024.pdf":
        "https://ppqs.gov.in/sites/default/files/major_uses_of_pesticides_insecticides_bio_insecticides_as_on_31.03.2024.pdf",
    "ICAR_biopesticide_technologies.pdf":
        "https://icar.org.in/sites/default/files/2022-06/ICAR-Technologies-Biopesticides.pdf",
}

# Only fetch these files from repos where the whole repo is not needed.
ALLOW = {
    "Solshine/CollegeOfAgricultureAndForestry_Agricultural_Crop_Dataset": ["Crop_recommendation.csv"],
}


def load_manifest():
    with open(HERE / "manifest.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fetch_docs():
    out = DATA / "reference_docs"
    out.mkdir(parents=True, exist_ok=True)
    for name, url in DOCS.items():
        dest = out / name
        if dest.exists():
            continue
        print(f"  doc  {name}")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                f.write(r.read())
        except Exception as e:  # keep going if a government site is down
            print(f"       failed ({e}); download it by hand: {url}")


def first_data_files(repo, patterns=None, n=1):
    """For --sample: the first n table files (parquet/csv/jsonl) of a big repo, plus its README."""
    from fnmatch import fnmatch

    from huggingface_hub import HfApi

    files = sorted(HfApi().list_repo_files(repo, repo_type="dataset"))
    data = [f for f in files if f.lower().endswith((".parquet", ".csv", ".jsonl"))
            and (not patterns or any(fnmatch(f, p) for p in patterns))]
    return ["README.md", *data[:n]]


def main(argv):
    rows = load_manifest()
    groups = sorted({r["group"] for r in rows})
    if "--list" in argv:
        for g in groups:
            print(f"[{g}]")
            for r in rows:
                if r["group"] == g:
                    print(f"  {r['repo_id']}  ({r['size']}, {r['license']})")
        return
    sample = "--sample" in argv  # images/large: fetch only the first data file of each repo
    argv = [a for a in argv if a != "--sample"]
    if "--only" in argv:
        only = set(argv[argv.index("--only") + 1:])
        unknown = only - {r["repo_id"] for r in rows}
        if unknown:
            sys.exit(f"Not in manifest: {', '.join(sorted(unknown))}")
        rows = [r for r in rows if r["repo_id"] in only]
        argv = sorted({r["group"] for r in rows})
    wanted = set(argv) or {"small"}
    if "all" in wanted:
        wanted = set(groups)
    bad = wanted - set(groups)
    if bad:
        sys.exit(f"Unknown group(s): {', '.join(bad)}. Choose from: {', '.join(groups)}, all")

    try:
        from huggingface_hub import snapshot_download
    except ImportError:
        sys.exit("Run: pip install -U huggingface_hub")

    failed = []
    for r in rows:
        if r["group"] not in wanted:
            continue
        repo = r["repo_id"]
        dest = DATA / repo.replace("/", "__")
        print(f"\n== {repo}  [{r['size']}]  -> {dest}")
        patterns = ALLOW.get(repo)
        if sample and r["group"] in ("images", "large"):
            patterns = first_data_files(repo, patterns)
            print(f"   sample only: {patterns}")
        try:
            snapshot_download(
                repo_id=repo,
                repo_type="dataset",
                local_dir=dest,
                allow_patterns=patterns,
            )
        except Exception as e:
            msg = str(e).splitlines()[0]
            hint = " (gated: accept terms on its HF page and run `hf auth login`)" if r["gated"] == "yes" else ""
            print(f"   FAILED: {msg}{hint}")
            failed.append(repo)

    print("\nReference PDFs:")
    fetch_docs()

    print("\nDone." if not failed else "\nDone, but these failed:\n  " + "\n  ".join(failed))


if __name__ == "__main__":
    main(sys.argv[1:])

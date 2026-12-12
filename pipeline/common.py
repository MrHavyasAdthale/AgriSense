"""Shared loading and cleaning helpers for Phase 1 (load and clean the data).

Cleaning rules come from the data dictionary in docs/AgriSenseproblemStatement.md:
snake_case columns, trimmed text, one crop vocabulary (lower-case ids),
UTC timestamps, numeric columns as numbers, valid ranges for soil values,
prices in Rs per quintal with min <= modal <= max, and source + license on
every row.
"""
from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA_DIR = ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"

# Valid ranges from the data dictionary (B4) plus physical limits for dataset-only fields.
RANGES = {
    "soil_moisture": (0, 100), "soil_temp": (-5, 60), "ph": (3, 10), "ec": (0, 10),
    "humidity": (0, 100), "temperature": (-10, 60), "rainfall": (0, 15000),
    "n": (0, 1000), "p": (0, 1000), "k": (0, 2000),
    "clay_pct": (0, 100), "sand_pct": (0, 100), "organic_matter_pct": (0, 100),
    "total_nitrogen_pct": (0, 100), "boron_ppm": (0, 100), "p2o5_kg_ha": (0, 2000),
    "lat": (-90, 90), "lon": (-180, 180),
}

DOSE_PATTERN = re.compile(
    r"\b\d+(\.\d+)?\s*(ml|g|gm|kg|l|litre|liter)s?\s*(/|per)\s*(l|litre|liter|acre|ha|hectare|tank)\b"
    r"|\b\d+(\.\d+)?\s*%\s*(ec|wp|sc|sl|wg|dp|gr)\b",
    re.IGNORECASE,
)


@dataclass
class CleanResult:
    """What one cleaner produced, for the report."""

    name: str
    source: str
    license: str
    rows_in: int = 0
    rows_out: int = 0
    dropped: dict[str, int] = field(default_factory=dict)
    outputs: list[str] = field(default_factory=list)
    samples: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    status: str = "ok"  # ok / skipped / failed

    def drop(self, reason: str, n: int) -> None:
        if n:
            self.dropped[reason] = self.dropped.get(reason, 0) + int(n)


# --- names --------------------------------------------------------------------


def snake(name: str) -> str:
    name = re.sub(r"[^0-9a-zA-Z]+", "_", str(name).strip())
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return re.sub(r"_+", "_", name).strip("_").lower()


def snake_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.rename(columns={c: snake(c) for c in df.columns})


@lru_cache
def _crop_lookup() -> dict[str, str]:
    vocab = yaml.safe_load((HERE / "crop_vocab.yaml").read_text(encoding="utf-8"))
    lookup: dict[str, str] = {}
    for canonical, aliases in vocab.items():
        for name in [canonical, canonical.replace("_", " "), *(aliases or [])]:
            lookup[_crop_key(name)] = canonical
    return lookup


def _crop_key(name: str) -> str:
    return re.sub(r"\s+", " ", str(name).strip().lower().replace("_", " "))


def normalize_crop(name) -> str | None:
    """Maps any spelling to the crop vocabulary id; unknown crops become snake_case."""
    if name is None or (isinstance(name, float) and pd.isna(name)):
        return None
    text = str(name).strip()
    if not text:
        return None
    key = _crop_key(text)
    lookup = _crop_lookup()
    if key in lookup:
        return lookup[key]
    # PlantVillage style "Tomato___Early_blight" or "Pepper,_bell___healthy"
    for head in (text.split("___")[0], re.split(r"_{3}|\(", text)[0]):
        head = _crop_key(head).split(" leaf")[0].strip()
        if head in lookup:
            return lookup[head]
    return snake(text) or None


# --- values -------------------------------------------------------------------


def strip_text(df: pd.DataFrame) -> pd.DataFrame:
    for col in df.columns:
        if df[col].dtype == object or pd.api.types.is_string_dtype(df[col]):
            df[col] = df[col].map(_clean_cell)
    return df


_NULLS = {"", "nan", "NaN", "None", "NA", "N/A", "null"}


def _clean_cell(v):
    if not isinstance(v, str):
        return v
    v = re.sub(r"\s+", " ", v).strip()
    return None if v in _NULLS else v


def to_number(series: pd.Series) -> pd.Series:
    """'10.28 %', '54.91 kg/ha', '1,409' -> float."""
    if pd.api.types.is_numeric_dtype(series):
        return series.astype(float)
    cleaned = series.astype(str).str.replace(",", "", regex=False).str.extract(r"(-?\d+(?:\.\d+)?)")[0]
    return pd.to_numeric(cleaned, errors="coerce")


def apply_ranges(df: pd.DataFrame, result: CleanResult, columns: list[str] | None = None) -> pd.DataFrame:
    """Drops rows with a value outside its valid range (missing values are kept)."""
    for col in columns or [c for c in df.columns if c in RANGES]:
        lo, hi = RANGES[col]
        bad = df[col].notna() & ~df[col].between(lo, hi)
        result.drop(f"{col} outside {lo}..{hi}", bad.sum())
        df = df[~bad]
    return df


def drop_empty_and_duplicates(df: pd.DataFrame, result: CleanResult, key: list[str] | None = None) -> pd.DataFrame:
    before = len(df)
    df = df.dropna(how="all")
    result.drop("empty row", before - len(df))
    before = len(df)
    try:
        df = df.drop_duplicates(subset=key)
    except TypeError:  # unhashable list/dict cells
        df = df.loc[~df.astype(str).duplicated(subset=key)]
    result.drop("duplicate", before - len(df))
    return df


def to_utc(series: pd.Series, dayfirst: bool = False) -> pd.Series:
    return pd.to_datetime(series, errors="coerce", utc=True, dayfirst=dayfirst)


SCRIPTS = [  # Unicode block -> language (Bengali script is shared by Bengali and Assamese)
    ("\u0900", "\u097f", "hi"), ("\u0980", "\u09ff", "bn"), ("\u0a00", "\u0a7f", "pa"),
    ("\u0a80", "\u0aff", "gu"), ("\u0b00", "\u0b7f", "or"), ("\u0b80", "\u0bff", "ta"),
    ("\u0c00", "\u0c7f", "te"), ("\u0c80", "\u0cff", "kn"), ("\u0d00", "\u0d7f", "ml"),
    ("\u0600", "\u06ff", "ur"),
]


def detect_language(text) -> str | None:
    """Script-based guess, good enough to tell English from Indian languages."""
    if not isinstance(text, str) or not text.strip():
        return None
    counts: dict[str, int] = {}
    for ch in text:
        for lo, hi, lang in SCRIPTS:
            if lo <= ch <= hi:
                counts[lang] = counts.get(lang, 0) + 1
                break
    letters = sum(ch.isalpha() for ch in text) or 1
    if counts and max(counts.values()) / letters > 0.3:
        return max(counts, key=counts.get)
    words = re.findall(r"[a-z]+", text.lower())
    if words and sum(w in SWAHILI for w in words) / len(words) > 0.12:
        return "sw"
    return "en"


SWAHILI = {"na", "kwa", "ya", "wa", "ni", "za", "katika", "kama", "hii", "ili", "au", "pia", "yako", "mimea",
           "shamba", "mahindi", "maji", "udongo", "kuboresha", "unaweza", "hivyo", "kuwa"}


def may_contain_dose(text) -> bool:
    return bool(isinstance(text, str) and DOSE_PATTERN.search(text))


def add_provenance(df: pd.DataFrame, source: str, license: str) -> pd.DataFrame:
    df = df.copy()
    df["source"] = source
    df["license"] = license
    return df


# --- files --------------------------------------------------------------------


def dataset_dir(repo_id: str) -> Path:
    return DATA_DIR / repo_id.replace("/", "__")


TABLE_SUFFIXES = {".parquet", ".csv", ".json", ".jsonl"}


def table_files(folder: Path, pattern: str = "*") -> list[Path]:
    if not folder.exists():
        return []
    return sorted(
        p for p in folder.rglob(pattern)
        if p.is_file() and p.suffix.lower() in TABLE_SUFFIXES and ".cache" not in p.parts
    )


def _index_to_column(df: pd.DataFrame) -> pd.DataFrame:
    """Some parquet files keep a real column (e.g. it4lia result_time) as the index."""
    if any(name is not None for name in df.index.names):
        return df.reset_index()
    return df


def read_table(path: Path, columns: list[str] | None = None) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return _index_to_column(pd.read_parquet(path, columns=columns))
    if suffix == ".csv":
        return pd.read_csv(path, usecols=columns, low_memory=False)
    if suffix == ".jsonl":
        return pd.read_json(path, lines=True)
    try:
        return pd.read_json(path)
    except ValueError:
        return pd.read_json(path, lines=True)


def read_tables(folder: Path, pattern: str = "*", max_rows: int | None = None) -> pd.DataFrame | None:
    frames = []
    total = 0
    for path in table_files(folder, pattern):
        try:
            df = read_table(path)
        except ValueError:  # e.g. a stats/summary .json that is not a table
            continue
        df["_file"] = str(path.relative_to(folder))
        frames.append(df)
        total += len(df)
        if max_rows and total >= max_rows:
            break
    if not frames:
        return None
    df = pd.concat(frames, ignore_index=True)
    return df.head(max_rows) if max_rows else df


def iter_batches(path: Path, batch_rows: int = 500_000, columns: list[str] | None = None) -> Iterator[pd.DataFrame]:
    """Streams big parquet / csv / jsonl files without loading them whole."""
    suffix = path.suffix.lower()
    if suffix == ".parquet":
        for batch in pq.ParquetFile(path).iter_batches(batch_size=batch_rows, columns=columns):
            yield _index_to_column(batch.to_pandas())
    elif suffix == ".csv":
        yield from pd.read_csv(path, chunksize=batch_rows, low_memory=False)
    elif suffix == ".jsonl":
        yield from pd.read_json(path, lines=True, chunksize=batch_rows)
    else:
        yield read_table(path, columns)


def non_binary_columns(path: Path) -> list[str]:
    """Parquet columns that are not image bytes, so image datasets can be indexed cheaply."""
    schema = pq.read_schema(path)
    keep = []
    for f in schema:
        t = f.type
        if pa.types.is_binary(t) or pa.types.is_large_binary(t):
            continue
        if pa.types.is_struct(t) and any(pa.types.is_binary(c.type) or pa.types.is_large_binary(c.type) for c in t):
            continue
        keep.append(f.name)
    return keep


class ParquetSink:
    """Appends cleaned batches to one parquet file with a stable schema."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.writer: pq.ParquetWriter | None = None
        self.schema: pa.Schema | None = None
        self.rows = 0
        path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, df: pd.DataFrame) -> None:
        if df.empty:
            return
        table = pa.Table.from_pandas(df, preserve_index=False)
        if self.writer is None:
            self.schema = table.schema
            self.writer = pq.ParquetWriter(self.path, self.schema)
        else:
            table = table.select(self.schema.names).cast(self.schema, safe=False)
        self.writer.write_table(table)
        self.rows += len(df)

    def close(self) -> None:
        if self.writer is not None:
            self.writer.close()


def save(df: pd.DataFrame, name: str, result: CleanResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{name}.parquet"
    df.to_parquet(path, index=False)
    result.outputs.append(f"{out_dir.name}/{path.name}")
    result.rows_out += len(df)
    if not result.samples:
        result.samples = sample_rows(df)


def sample_rows(df: pd.DataFrame, n: int = 5) -> list[dict]:
    if df.empty:
        return []
    picked = df.sample(min(n, len(df)), random_state=7) if len(df) > n else df
    rows = []
    for rec in picked.to_dict("records"):
        clean = {}
        for k, v in rec.items():
            if isinstance(v, str) and len(v) > 120:
                v = v[:117] + "..."
            elif isinstance(v, pd.Timestamp):
                v = v.isoformat()
            elif isinstance(v, float) and pd.isna(v):
                v = None
            clean[k] = v
        rows.append(clean)
    return rows

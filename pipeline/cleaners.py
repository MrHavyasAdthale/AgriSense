"""One cleaner per dataset group. Each reads data/<owner>__<name>/ and writes data/processed/.

Every cleaner follows the data dictionary rules (see common.py) and fills a CleanResult
with row counts, drop reasons and sample rows for the report.
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .common import (
    CleanResult,
    ParquetSink,
    detect_language,
    add_provenance,
    apply_ranges,
    drop_empty_and_duplicates,
    iter_batches,
    may_contain_dose,
    non_binary_columns,
    normalize_crop,
    read_table,
    read_tables,
    sample_rows,
    save,
    snake,
    snake_columns,
    strip_text,
    table_files,
    to_number,
    to_utc,
)

QA_COLUMNS = ["question", "answer", "crop", "disease", "topic", "language", "region",
              "source", "license", "may_contain_dose"]


@dataclass
class Options:
    max_rows: int | None = None  # cap rows per dataset for quick runs


@dataclass
class Spec:
    name: str
    repos: list[str]
    license: str
    fn: Callable[[list[Path], Path, CleanResult, Options], None]
    flag: str = ""  # shown in the report: nc / nd / not-stated / gated


def pick(df: pd.DataFrame, *names: str) -> str | None:
    """First column that exists, after snake_case naming."""
    for n in names:
        if n in df.columns:
            return n
    return None


def col(df: pd.DataFrame, *names: str) -> pd.Series:
    c = pick(df, *names)
    return df[c] if c else pd.Series([None] * len(df), index=df.index, dtype=object)


def _load(folder: Path, opts: Options, pattern: str = "*") -> pd.DataFrame | None:
    df = read_tables(folder, pattern, opts.max_rows)
    if df is None:
        return None
    return strip_text(snake_columns(df))


# --- F10 crop recommendation ----------------------------------------------------


def clean_crop_recommendation(folders, out, r, opts):
    frames = []
    for folder in folders:
        df = _load(folder, opts, "*.csv")
        if df is None or not pick(df, "label", "crop"):
            continue
        r.rows_in += len(df)
        crop = col(df, "label", "crop")
        clean = pd.DataFrame({
            "n": to_number(col(df, "n", "nitrogen")),
            "p": to_number(col(df, "p", "phosphorus")),
            "k": to_number(col(df, "k", "potassium")),
            "temperature": to_number(col(df, "temperature")),
            "humidity": to_number(col(df, "humidity")),
            "ph": to_number(col(df, "ph")),
            "rainfall": to_number(col(df, "rainfall")),
            "crop": crop.map(normalize_crop),
        })
        frames.append(add_provenance(clean, folder.name.replace("__", "/"), r.license))
    if not frames:
        return
    df = pd.concat(frames, ignore_index=True)
    before = len(df)
    df = df.dropna(subset=["crop", "n", "p", "k", "ph"])
    r.drop("missing crop or N/P/K/pH", before - len(df))
    df = apply_ranges(df, r)
    df = drop_empty_and_duplicates(df, r, key=[c for c in df.columns if c != "source"])
    save(df, "crop_recommendation", r, out)
    r.notes.append(f"{df['crop'].nunique()} crops")


# --- F2/F3/F21 soil samples -------------------------------------------------------


def clean_soil_samples(folders, out, r, opts):
    df = _load(folders[0], opts)
    if df is None:
        return
    r.rows_in = len(df)
    clean = pd.DataFrame({
        "location": col(df, "location"),
        "lat": to_number(col(df, "latitude", "lat")),
        "lon": to_number(col(df, "longitude", "lon", "lng")),
        "parent_soil": col(df, "parentsoil", "parent_soil"),
        "ph": to_number(col(df, "ph")),
        "clay_pct": to_number(col(df, "clay")),
        "sand_pct": to_number(col(df, "sand")),
        "organic_matter_pct": to_number(col(df, "organic_matter", "organicmatter")),
        "total_nitrogen_pct": to_number(col(df, "total_nitrogen", "totalnitrogen")),
        "boron_ppm": to_number(col(df, "boron")),
        "p2o5_kg_ha": to_number(col(df, "p2o5", "p_2_o_5")),
    })
    clean = add_provenance(clean, r.source, r.license)
    before = len(clean)
    clean = clean.dropna(subset=["ph"])
    r.drop("missing pH", before - len(clean))
    clean = apply_ranges(clean, r)
    clean = drop_empty_and_duplicates(clean, r)
    save(clean, "soil_samples", r, out)


# --- F2/F5 it4lia soil moisture (ND: summary statistics only) -------------------------


def clean_it4lia(folders, out, r, opts):
    files = [p for p in table_files(folders[0]) if "field_sensor" in p.name]
    if not files:
        return
    stats = []
    for path in files:
        for df in iter_batches(path, columns=None):
            df = snake_columns(df)
            r.rows_in += len(df)
            value = to_number(col(df, "result", "value"))
            frame = pd.DataFrame({
                "time": to_utc(col(df, "result_time", "time")),
                "sensor_type": col(df, "sensor_type").astype(str).str.lower(),
                "depth_cm": to_number(col(df, "ground_offset")).abs(),  # already in cm (-10 .. -80)
                "value": value,
            }).dropna(subset=["time", "value"])
            r.drop("missing time or value", len(df) - len(frame))
            moisture = frame["sensor_type"].str.contains("moist|vwc|water", regex=True)
            bad = moisture & ~frame["value"].between(0, 100)
            r.drop("soil moisture outside 0..100", bad.sum())
            frame = frame[~bad]
            frame["month"] = frame["time"].dt.month
            stats.append(frame)
            if opts.max_rows and r.rows_in >= opts.max_rows:
                break
    df = pd.concat(stats, ignore_index=True)
    profile = (
        df.groupby(["sensor_type", "depth_cm", "month"], dropna=False)["value"]
        .agg(count="count", mean="mean", std="std", min="min",
             p10=lambda s: s.quantile(0.1), p90=lambda s: s.quantile(0.9), max="max")
        .reset_index()
    )
    profile = add_provenance(profile, r.source, r.license)
    save(profile, "soil_moisture_profile", r, out)
    r.notes.append(f"{len(df):,} clean sensor readings summarised; ND license, so only statistics are saved")


# --- F9/F15 yield --------------------------------------------------------------------


def _yield_frame(df, state, district, crop, season, year, area, production, yld, extra=None):
    clean = pd.DataFrame({
        "state": col(df, *state).str.title() if pick(df, *state) else None,
        "district": col(df, *district).astype("string").str.title() if pick(df, *district) else None,
        "crop": col(df, *crop).map(normalize_crop),
        "season": col(df, *season).astype("string").str.strip().str.lower(),
        "year": to_number(col(df, *year)).astype("Int64"),
        "area_ha": to_number(col(df, *area)),
        "production": to_number(col(df, *production)),
        "yield": to_number(col(df, *yld)),
    })
    for name, aliases in (extra or {}).items():
        clean[name] = to_number(col(df, *aliases))
    return clean


def _finish_yield(clean, r):
    before = len(clean)
    clean = clean.dropna(subset=["crop", "year"])
    r.drop("missing crop or year", before - len(clean))
    for c in ("area_ha", "production", "yield"):
        bad = clean[c].notna() & (clean[c] < 0)
        r.drop(f"negative {c}", bad.sum())
        clean = clean[~bad]
    return drop_empty_and_duplicates(clean, r)


def clean_yield_state(folders, out, r, opts):
    df = _load(folders[0], opts)
    if df is None:
        return
    r.rows_in = len(df)
    clean = _yield_frame(df, ["state"], ["district"], ["crop"], ["season"], ["year", "crop_year"],
                         ["area"], ["production"], ["yield"],
                         {"annual_rainfall_mm": ["annual_rainfall"], "fertilizer_kg": ["fertilizer"],
                          "pesticide_kg": ["pesticide"]})
    clean = add_provenance(_finish_yield(clean, r), r.source, r.license)
    save(clean, "yield_state", r, out)


def clean_yield_district(folders, out, r, opts):
    files = table_files(folders[0], "*panel*") or table_files(folders[0])
    if not files:
        return
    df = strip_text(snake_columns(read_table(files[0])))
    if opts.max_rows:
        df = df.head(opts.max_rows)
    r.rows_in = len(df)
    clean = _yield_frame(df, ["state_name", "state"], ["district_name", "district"], ["crop"],
                         ["season"], ["year", "crop_year"], ["area_ha", "area"], ["production"], ["yield"])
    clean = add_provenance(_finish_yield(clean, r), r.source, r.license)
    save(clean, "yield_district", r, out)


# --- Knowledge-base Q&A (one schema) ---------------------------------------------------


def _qa_frame(df, r, *, question, answer, crop=(), disease=(), topic=(), language=(), region=(),
              default_language="en", default_region=None):
    clean = pd.DataFrame({
        "question": col(df, *question),
        "answer": col(df, *answer),
        "crop": col(df, *crop).map(normalize_crop) if crop and pick(df, *crop) else None,
        "disease": col(df, *disease) if disease and pick(df, *disease) else None,
        "topic": col(df, *topic) if topic and pick(df, *topic) else None,
        "language": col(df, *language) if language and pick(df, *language) else None,
        "region": col(df, *region) if region and pick(df, *region) else default_region,
    })
    clean["question"] = clean["question"].astype("string").str.strip()
    clean["answer"] = clean["answer"].astype("string").str.strip()
    before = len(clean)
    clean = clean[clean["question"].str.len().fillna(0).ge(3) & clean["answer"].str.len().fillna(0).ge(2)]
    r.drop("empty question or answer", before - len(clean))
    clean = clean.copy()
    guess = clean["answer"].map(detect_language).fillna(clean["question"].map(detect_language))
    clean["language"] = clean["language"].fillna(guess).fillna(default_language)
    clean["source"] = r.source
    clean["license"] = r.license
    clean["may_contain_dose"] = clean["answer"].map(may_contain_dose)
    return clean[QA_COLUMNS]


def _qa_simple(name, **kw):
    def run(folders, out, r, opts):
        df = _load(folders[0], opts)
        if df is None:
            return
        r.rows_in = len(df)
        clean = _qa_frame(df, r, **kw)
        clean = drop_empty_and_duplicates(clean, r, key=["question", "answer"])
        save(clean, name, r, out)
        r.notes.append(f"{int(clean['may_contain_dose'].sum()):,} answers flagged may_contain_dose (N3)")
    return run


def clean_qa_agrillm(folders, out, r, opts):
    df = _load(folders[0], opts)
    if df is None:
        return
    rows = []
    for turns in col(df, "turns"):
        for t in list(turns) if turns is not None else []:
            if isinstance(t, dict):
                rows.append({"question": t.get("user"), "answer": t.get("assistant")})
    r.rows_in = len(rows)
    clean = _qa_frame(pd.DataFrame(rows, columns=["question", "answer"]), r,
                      question=["question"], answer=["answer"])
    clean = drop_empty_and_duplicates(clean, r, key=["question", "answer"])
    save(clean, "qa_agrillm", r, out)
    r.notes.append(f"{len(df):,} conversations exploded into turns")


def clean_qa_kcc(folders, out, r, opts):
    files = table_files(folders[0], "*.jsonl") or table_files(folders[0])
    if not files:
        return
    sink = ParquetSink(out / "qa_kcc.parquet")
    seen: set[int] = set()
    try:
        for path in files:
            for df in iter_batches(path, batch_rows=200_000):
                df = strip_text(snake_columns(df))
                r.rows_in += len(df)
                clean = _qa_frame(df, r, question=["query", "question"], answer=["answer"], crop=["crop"],
                                  topic=["category", "query_type"], language=["query_lang"],
                                  region=["state"], default_region="IN")
                keys = pd.util.hash_pandas_object(clean[["question", "answer"]], index=False)
                dup = keys.duplicated() | keys.isin(seen)
                r.drop("duplicate", dup.sum())
                clean = clean[~dup]
                seen.update(keys[~dup].tolist())
                sink.write(clean)
                if not r.samples:
                    r.samples = sample_rows(clean)
                if opts.max_rows and r.rows_in >= opts.max_rows:
                    break
    finally:
        sink.close()
    r.rows_out = sink.rows
    if sink.rows:
        r.outputs.append(f"{out.name}/qa_kcc.parquet")


PROMPT_WRAPPER = re.compile(r"^\s*Provide your response to the following prompt:\s*", re.IGNORECASE)
THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _unwrap_prompt(text):
    if not isinstance(text, str):
        return None
    m = re.search(r"<prompt>(.*?)</prompt>", text, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    return re.sub(r"</?prompt>", "", PROMPT_WRAPPER.sub("", text)).strip()


def _strip_think(text):
    return THINK.sub("", text).strip() if isinstance(text, str) else None


def clean_qa_afriadapt(folders, out, r, opts):
    """Only ~8% of rows have instruction; the rest carry the question in enhanced_prompt."""
    df = _load(folders[0], opts)
    if df is None:
        return
    r.rows_in = len(df)
    question = col(df, "instruction").where(col(df, "instruction").notna(), col(df, "enhanced_prompt").map(_unwrap_prompt))
    output = col(df, "output").map(_strip_think).replace({"": None})
    answer = output.where(output.notna(), col(df, "enhanced_completion").map(_strip_think))
    meta = col(df, "metadata")
    topic = meta.map(lambda m: m.get("focus") if isinstance(m, dict) else None)
    frame = pd.DataFrame({"question": question, "answer": answer, "topic": topic})
    clean = _qa_frame(frame, r, question=["question"], answer=["answer"], topic=["topic"],
                      default_region="East/Southern Africa")
    clean = drop_empty_and_duplicates(clean, r, key=["question", "answer"])
    save(clean, "qa_afriadapt", r, out)
    r.notes.append(f"languages: {clean['language'].value_counts().head(4).to_dict()}")


# --- Images: metadata index only (the pictures stay in data/<dataset>/) -----------------


def class_names(folder: Path) -> dict[str, str]:
    """ClassLabel names from the dataset card (dataset_info: features: class_label: names: {0: x})."""
    import yaml

    card = folder / "README.md"
    if not card.exists():
        return {}
    text = card.read_text(encoding="utf-8", errors="ignore")
    if not text.startswith("---"):
        return {}
    try:
        meta = yaml.safe_load(text.split("---", 2)[1]) or {}
    except yaml.YAMLError:
        return {}
    infos = meta.get("dataset_info") or []
    for info in infos if isinstance(infos, list) else [infos]:
        for feat in info.get("features", []) or []:
            names = (feat.get("dtype") or {}).get("class_label", {}).get("names") if isinstance(feat.get("dtype"), dict) else None
            if names:
                items = names.items() if isinstance(names, dict) else enumerate(names)
                return {str(k): str(v) for k, v in items}
    return {}


def _image_index(name, label_cols, crop_cols=("crop", "host"), disease_cols=("disease",), labels_are_crops=True):
    def run(folders, out, r, opts):
        frames = []
        for path in table_files(folders[0], "*.parquet"):
            cols = non_binary_columns(path)
            df = snake_columns(pd.read_parquet(path, columns=cols))
            df["file"] = str(path.relative_to(folders[0]))
            frames.append(df)
            if opts.max_rows and sum(map(len, frames)) >= opts.max_rows:
                break
        if not frames:
            # image folders laid out as <split>/<label>/<file>.jpg
            imgs = [p for p in folders[0].rglob("*") if p.suffix.lower() in {".jpg", ".jpeg", ".png"}]
            if not imgs:
                return
            frames = [pd.DataFrame({"file": [str(p.relative_to(folders[0])) for p in imgs],
                                    "label": [p.parent.name for p in imgs]})]
        df = strip_text(pd.concat(frames, ignore_index=True))
        r.rows_in = len(df)
        label = col(df, *label_cols, "label").astype("string")
        names = class_names(folders[0])
        if names:
            label = label.map(lambda v: names.get(str(v), v) if v is not None else v)
            r.notes.append("class ids mapped to names from the dataset card")
        if pick(df, *crop_cols):
            crop = col(df, *crop_cols)
        else:
            crop = label if labels_are_crops else pd.Series([None] * len(df), index=df.index)
        clean = pd.DataFrame({
            "file": df["file"],
            "row_in_file": df.groupby("file").cumcount(),
            "label": label.astype("string"),
            "crop": crop.map(normalize_crop),
            "disease": col(df, *disease_cols).astype("string") if pick(df, *disease_cols) else None,
            "split": col(df, "split") if pick(df, "split") else None,
        })
        clean = add_provenance(clean, r.source, r.license)
        before = len(clean)
        clean = clean.dropna(subset=["label"])
        r.drop("missing label", before - len(clean))
        save(clean, name, r, out)
        r.notes.append(f"{clean['label'].nunique()} classes")
    return run


# --- F11/F15 prices ----------------------------------------------------------------------


def _price_frame(df, r, *, date, dayfirst, modal, low=None, high=None):
    clean = pd.DataFrame({
        "date": to_utc(col(df, *date), dayfirst=dayfirst).dt.date,
        "state": col(df, "state").astype("string").str.title(),
        "district": col(df, "district").astype("string").str.title(),
        "market": col(df, "market").astype("string").str.title(),
        "commodity": col(df, "commodity").astype("string"),
        "crop": col(df, "commodity").map(normalize_crop),
        "variety": col(df, "variety").astype("string"),
        "min_price": to_number(col(df, *low)) if low else None,
        "max_price": to_number(col(df, *high)) if high else None,
        "modal_price": to_number(col(df, *modal)),
    })
    for c in ("date", "commodity", "modal_price"):
        before = len(clean)
        clean = clean.dropna(subset=[c])
        r.drop(f"missing {c}", before - len(clean))
    bad = clean["modal_price"] <= 0
    r.drop("price <= 0", bad.sum())
    clean = clean[~bad]
    if low and high:
        order = (clean["min_price"] <= clean["modal_price"]) & (clean["modal_price"] <= clean["max_price"])
        bad = clean["min_price"].notna() & clean["max_price"].notna() & ~order
        r.drop("not min <= modal <= max", bad.sum())
        clean = clean[~bad]
    clean = clean.copy()
    clean["unit"] = "Rs/quintal"
    clean["source"] = r.source
    clean["license"] = r.license
    return clean


def _stream_prices(name, files, out, r, opts, **kw):
    sink = ParquetSink(out / f"{name}.parquet")
    try:
        for path in files:
            for df in iter_batches(path):
                df = strip_text(snake_columns(df.drop(columns=[c for c in df.columns if str(c).startswith("Unnamed")])))
                r.rows_in += len(df)
                clean = drop_empty_and_duplicates(_price_frame(df, r, **kw), r)
                sink.write(clean)
                if not r.samples:
                    r.samples = sample_rows(clean)
                if opts.max_rows and r.rows_in >= opts.max_rows:
                    return
    finally:
        sink.close()
        r.rows_out = sink.rows
        if sink.rows:
            r.outputs.append(f"{out.name}/{name}.parquet")


def clean_prices_agmark(folders, out, r, opts):
    files = table_files(folders[0], "*.csv") or table_files(folders[0])
    if files:
        _stream_prices("prices_agmark", files, out, r, opts, date=["arrival_date", "date"], dayfirst=True,
                       modal=["modal_price"], low=["min_price"], high=["max_price"])


def clean_prices_mandibench(folders, out, r, opts):
    # Only series/all.parquet holds prices; catalog.parquet, forecasts/ and the root *.json are metadata.
    files = [p for p in table_files(folders[0], "*.parquet") if p.parent.name == "series" and p.stem != "catalog"]
    if files:
        _stream_prices("prices_mandibench", files, out, r, opts, date=["ts", "date"], dayfirst=False,
                       modal=["target", "modal_price"], low=["cov_min_price", "min_price"],
                       high=["cov_max_price", "max_price"])
        r.notes.append("modal price = target; min/max = cov_min_price/cov_max_price")


# --- F4/F11/F12/F15 TFSMAG time series ----------------------------------------------------

TFSMAG_EXPLODE = ("india_mandi", "weather_power", "wb_commodities", "climate_indices")


def clean_tfsmag(folders, out, r, opts):
    files = table_files(folders[0], "*.parquet")
    if not files:
        return
    meta, points = [], ParquetSink(out / "timeseries_tfsmag.parquet")
    try:
        for path in files:
            config = path.parent.name if path.parent != folders[0] else path.stem
            df = snake_columns(read_table(path))
            r.rows_in += len(df)
            df["config"] = config
            keep = [c for c in df.columns if c not in ("timestamps", "values")]
            meta.append(df[keep])
            if not any(k in str(path).lower() for k in TFSMAG_EXPLODE) or "timestamps" not in df:
                continue
            long = df[["series_id", "timestamps", "values"]].explode(["timestamps", "values"])
            long = pd.DataFrame({
                "series_id": long["series_id"].astype("string"),
                "time": to_utc(long["timestamps"]),
                "value": pd.to_numeric(long["values"], errors="coerce"),
                "config": config,
            }).dropna(subset=["time", "value"])
            points.write(long)
            if opts.max_rows and points.rows >= opts.max_rows:
                break
    finally:
        points.close()
    series = strip_text(pd.concat(meta, ignore_index=True))
    series = add_provenance(series, r.source, r.license)
    save(series, "timeseries_tfsmag_series", r, out)
    if points.rows:
        r.outputs.append(f"{out.name}/timeseries_tfsmag.parquet")
        r.notes.append(f"{points.rows:,} time series points from {', '.join(TFSMAG_EXPLODE)}")


# --- registry -------------------------------------------------------------------------------

SPECS: list[Spec] = [
    Spec("crop_recommendation", ["Solshine/CollegeOfAgricultureAndForestry_Agricultural_Crop_Dataset",
                                 "AbhinavManoj/Learning"], "CC / MIT", clean_crop_recommendation),
    Spec("soil_samples", ["Prazzwal07/soil_data"], "Not stated", clean_soil_samples, "not-stated"),
    Spec("soil_moisture_profile", ["it4lia/soil_moisture_dataset"], "CC BY-NC-ND 4.0", clean_it4lia, "nd"),
    Spec("yield_state", ["v8shanth/india-crop-yield-prediction"], "Apache 2.0", clean_yield_state),
    Spec("yield_district", ["judicialmind/CropBench"], "CC BY-NC-SA 4.0", clean_yield_district, "gated, nc"),
    Spec("qa_kisanvaani", ["KisanVaani/agriculture-qa-english-only"], "Apache 2.0",
         _qa_simple("qa_kisanvaani", question=["question"], answer=["answers", "answer"])),
    Spec("qa_crop_disease", ["ixrbhii/crop-disease-qa"], "CC BY 4.0",
         _qa_simple("qa_crop_disease", question=["question"], answer=["answer"], crop=["crop"],
                    disease=["disease"], topic=["category"])),
    Spec("qa_multilingual", ["vinod-anbalagan/indian-agri-advice-multilingual"], "CC BY 4.0",
         _qa_simple("qa_multilingual", question=["question"], answer=["answer"], crop=["crop_primary"],
                    topic=["category"], language=["language", "lang", "language_code"], region=["region"],
                    default_region="IN")),
    Spec("qa_agriground", ["Jainamshahhh/agriground"], "CC BY-NC-SA 4.0",
         _qa_simple("qa_agriground", question=["prompt"], answer=["completion"], topic=["category"]), "nc"),
    Spec("qa_afriadapt", ["vancouverevs/adaption-afriadapt-agri-qa"], "Not stated",
         clean_qa_afriadapt, "not-stated"),
    Spec("qa_agrillm", ["AI71ai/agrillm-train-146k"], "Apache 2.0", clean_qa_agrillm),
    Spec("qa_kcc", ["judicialmind/KCC-Pairs"], "CC BY-NC-SA 4.0", clean_qa_kcc, "gated, nc"),
    Spec("images_plantvillage", ["mohanty/PlantVillage"], "CC BY-SA 3.0",
         _image_index("images_plantvillage", ["label"])),
    Spec("images_plantdoc", ["geraldmc/plantdoc-full"], "CC BY 4.0",
         _image_index("images_plantdoc", ["class_label"])),
    Spec("images_ip102_pests", ["Project-AgML/CT_PestNet_crop_pest_classification"], "CC BY 4.0",
         _image_index("images_ip102_pests", ["label"], crop_cols=("crop",), labels_are_crops=False)),
    Spec("images_pest_disease", ["Project-AgML/crop_pest_disease_classification"], "CC BY 4.0",
         _image_index("images_pest_disease", ["label"])),
    Spec("images_crop_and_weed", ["Voxel51/CropAndWeed"], "Custom non-commercial",
         _image_index("images_crop_and_weed", ["label", "ground_truth"]), "nc"),
    Spec("prices_agmark", ["Shiva1567867/AGMARK_Commodity_Pricing_Variety_Wise_Daily_Market_Prices_Data_Commodity_2022_2025"],
         "MIT", clean_prices_agmark),
    Spec("prices_mandibench", ["judicialmind/MandiBench"], "CC BY-NC-SA 4.0", clean_prices_mandibench, "gated, nc"),
    Spec("timeseries_tfsmag", ["Viharikvs/TFSMAG"], "Mixed per source", clean_tfsmag, "gated"),
]
# The 21st source, the CIB&RC pesticide PDF, is text for the knowledge base: knowledge/ingest.py reads it.

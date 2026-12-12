"""Phase 2: structure-aware chunking (strategy in docs/implementation.md, Phase 2).

    python -m pipeline.chunk                     # everything in data/processed
    python -m pipeline.chunk --only qa_crop_disease cibrc_pdf
    python -m pipeline.chunk --max-rows 2000     # quick run

Reads data/processed/qa_*.parquet, knowledge/docs/*.md and data/reference_docs/*.pdf.
Writes data/processed/chunks/<source>.parquet, chunks_core.parquet (the deploy index),
disease_info.json (offline disease info, one entry per F6 model label) and _chunk_report.md.
Numbers (prices, yield, soil, crop recommendation, image indexes) are not chunked:
they stay as tables for filter lookups.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import pandas as pd
import yaml

from .common import DATA_DIR, ROOT, _crop_lookup, may_contain_dose, normalize_crop

ENGLISH_MAX = 1000     # all-MiniLM-L6-v2 reads 256 tokens, about 1,000 English characters
INDIC_MAX = 400        # multilingual MiniLM reads 128 tokens, about 400 characters of Indic text
OVERLAP = 100
QUESTION_MAX = 300     # a repeated question header is cut to this length
CIBRC_MAX = 600
PROSE_MAX = 800
CORE_LIMIT = 50_000
# Chunk budgets for the big sources in the deploy index (whole answers are kept together).
# 9.1k crop-disease + 2.4k KisanVaani + 17.3k multilingual + ~0.2k PDFs/notes + these = about 48k.
CORE_CAPS = {"qa_agriground": 10_000, "qa_agrillm": 9_000}
LATIN_LANGS = {"en", "sw"}

COLUMNS = ["chunk_id", "parent_id", "chunk_no", "n_chunks", "text", "question", "crop", "disease", "topic",
           "language", "region", "source", "license", "may_contain_dose", "official", "page", "core", "chars"]

FARMING = re.compile(
    r"\b(?:farm\w*|crop\w*|soil\w*|seed\w*|sow\w*|harvest\w*|irrigat\w*|fertili[sz]\w*|manure|compost|pest\w*|"
    r"insect\w*|disease\w*|fung\w*|weed\w*|yield\w*|plant\w*|livestock|cattle|dairy|poultry|goat\w*|"
    r"agri\w*|agronom\w*|horticult\w*|orchard|mulch\w*|kharif|rabi|zaid|mandi|shamba|maize|rice|paddy|wheat|"
    r"millet\w*|sorghum|cassava|beans?|tomato\w*|potato\w*|onion\w*|cotton|coffee|tea|banana\w*|vegetable\w*|"
    r"fruit\w*|greenhouse|tractor\w*|graz\w*|fodder|kvk|icar|krishi|kisan)\b",
    re.IGNORECASE,
)
INDIA = re.compile(
    r"\b(?:india\w*|kharif|rabi|zaid|taluka|tehsil|mandi|kvk|icar|krishi|kisan|"
    r"andhra|telangana|karnataka|kerala|tamil|maharashtra|gujarat|rajasthan|punjab|haryana|bihar|odisha|orissa|"
    r"bengal|assam|madhya pradesh|uttar pradesh|uttarakhand|himachal|jharkhand|chhattisgarh|goa|manipur|"
    r"meghalaya|mizoram|nagaland|tripura|sikkim|arunachal|kashmir|ladakh|delhi|vidarbha|marathwada|deccan)\b",
    re.IGNORECASE,
)
AGRILLM_WRAPPER = re.compile(r"^.*?###\s*QUESTION:\s*", re.DOTALL | re.IGNORECASE)
AGRILLM_TAIL = re.compile(r"\s*###\s*(ANSWER|RESPONSE)\s*:?\s*$", re.IGNORECASE)
THINK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


@dataclass
class Report:
    name: str
    rows_in: int = 0
    rows_used: int = 0
    chunks: int = 0
    core: int = 0
    dropped: dict[str, int] = field(default_factory=dict)
    samples: list[dict] = field(default_factory=list)
    status: str = "ok"
    notes: list[str] = field(default_factory=list)

    def drop(self, reason: str, n: int) -> None:
        if n:
            self.dropped[reason] = self.dropped.get(reason, 0) + int(n)


# --- text splitting -----------------------------------------------------------------------


def _pieces(text: str, max_chars: int) -> list[str]:
    """Paragraphs, then sentences, then hard cuts, each at most max_chars."""
    out = []
    for para in (p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()):
        if len(para) <= max_chars:
            out.append(para)
            continue
        for sent in (s.strip() for s in re.split(r"(?<=[.!?।॥])\s+|\n", para) if s.strip()):
            while len(sent) > max_chars:
                cut = sent.rfind(" ", 0, max_chars)
                cut = cut if cut > max_chars // 2 else max_chars
                out.append(sent[:cut].strip())
                sent = sent[cut:].strip()
            if sent:
                out.append(sent)
    return out


def split_text(text: str, max_chars: int, overlap: int = OVERLAP) -> list[str]:
    """Packs paragraphs/sentences into chunks; each chunk after the first starts with the tail of the last."""
    chunks: list[str] = []
    current = ""
    for piece in _pieces(text, max_chars):
        if current and len(current) + 1 + len(piece) > max_chars:
            chunks.append(current)
            tail = _tail(current, overlap)
            current = f"{tail} {piece}".strip() if tail and len(tail) + 1 + len(piece) <= max_chars else piece
        else:
            current = f"{current} {piece}".strip() if current else piece
    if current:
        chunks.append(current)
    return chunks


def _tail(text: str, overlap: int) -> str:
    if overlap <= 0 or len(text) <= overlap:
        return ""
    tail = text[-overlap:]
    space = tail.find(" ")
    return "…" + tail[space + 1:] if space >= 0 else ""


def qa_chunks(question: str, answer: str, max_chars: int) -> list[str]:
    """One chunk if the pair fits, otherwise answer pieces each headed by the question."""
    whole = f"Q: {question}\nA: {answer}"
    if len(whole) <= max_chars:
        return [whole]
    q = question if len(question) <= QUESTION_MAX else question[: QUESTION_MAX - 1].rsplit(" ", 1)[0] + "…"
    header = f"Q: {q}\nA: "
    budget = max(max_chars - len(header), max_chars // 3)
    return [header + piece for piece in split_text(answer, budget)]


def stable_id(*parts) -> str:
    return hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:24]


# --- tagging ----------------------------------------------------------------------------------


# Aliases too ambiguous to tag from free text ("200 gram per acre", "til" in Hindi, "tea" time).
TAG_SKIP = {"gram", "til", "tea", "pea", "tur", "jau", "orange", "lemon", "squash", "cherry", "date"}


@lru_cache
def _crop_pattern() -> re.Pattern:
    names = sorted((k for k in _crop_lookup() if len(k) >= 3 and k not in TAG_SKIP), key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")s?\b", re.IGNORECASE)


def tag_crop(*texts) -> str | None:
    pattern = _crop_pattern()
    for text in texts:
        if isinstance(text, str):
            m = pattern.search(text.replace("_", " "))
            if m:
                return normalize_crop(m.group(1))
    return None


@lru_cache
def _disease_pattern(names: tuple[str, ...]) -> re.Pattern | None:
    names = tuple(n for n in names if len(n) >= 4)
    if not names:
        return None
    return re.compile(r"\b(" + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True)) + r")\b",
                      re.IGNORECASE)


def tag_disease(names: tuple[str, ...], *texts) -> str | None:
    pattern = _disease_pattern(names)
    if pattern is None:
        return None
    for text in texts:
        if isinstance(text, str):
            m = pattern.search(text)
            if m:
                return m.group(1).lower()
    return None


def disease_vocab(processed: Path) -> tuple[str, ...]:
    names: set[str] = set()
    for file, column in (("qa_crop_disease.parquet", "disease"), ("images_plantdoc.parquet", "disease")):
        path = processed / file
        if path.exists():
            values = pd.read_parquet(path, columns=[column])[column].dropna().astype(str)
            names.update(v.strip().lower() for v in values if v.strip().lower() not in {"healthy", "none", "nan"})
    return tuple(sorted(names))


# --- Q&A sources ------------------------------------------------------------------------------


@dataclass
class QASource:
    name: str
    file: str
    official: bool = False
    clean_question: Callable[[str], str] | None = None
    keep: Callable[[pd.DataFrame], pd.Series] | None = None     # topical filter
    core: Callable[[pd.DataFrame], pd.Series] | str = "all"      # "all", "none" or a row mask


def _agrillm_question(q: str) -> str:
    return AGRILLM_TAIL.sub("", AGRILLM_WRAPPER.sub("", q)).strip()


def _farming(df: pd.DataFrame) -> pd.Series:
    return (df["question"].fillna("") + " " + df["answer"].fillna("").str[:600]).str.contains(FARMING)


def _india(df: pd.DataFrame) -> pd.Series:
    return (df["question"].fillna("") + " " + df["answer"].fillna("").str[:600]).str.contains(INDIA)


QA_SOURCES = [
    QASource("qa_crop_disease", "qa_crop_disease.parquet"),
    QASource("qa_kisanvaani", "qa_kisanvaani.parquet"),
    QASource("qa_multilingual", "qa_multilingual.parquet"),
    QASource("qa_agriground", "qa_agriground.parquet", keep=_farming, core=_india),
    QASource("qa_afriadapt", "qa_afriadapt.parquet", keep=_farming, core="none"),
    QASource("qa_agrillm", "qa_agrillm.parquet", clean_question=_agrillm_question, core="agrillm"),
    QASource("qa_kcc", "qa_kcc.parquet", core="none"),
]


def chunk_qa(src: QASource, processed: Path, out: Path, rep: Report, diseases: tuple[str, ...],
             max_rows: int | None) -> pd.DataFrame | None:
    path = processed / src.file
    if not path.exists():
        rep.status, rep.notes = "skipped", ["not cleaned yet (python -m pipeline.clean)"]
        return None
    df = pd.read_parquet(path)
    if max_rows:
        df = df.head(max_rows)
    rep.rows_in = len(df)
    df["question"] = df["question"].astype("string").fillna("").map(lambda s: THINK.sub("", s).strip())
    df["answer"] = df["answer"].astype("string").fillna("").map(lambda s: THINK.sub("", s).strip())
    if src.clean_question:
        df["question"] = df["question"].map(src.clean_question)
    empty = (df["question"].str.len() < 3) | (df["answer"].str.len() < 2)
    rep.drop("empty after cleaning", empty.sum())
    df = df[~empty]
    if src.keep is not None:
        on_topic = src.keep(df)
        rep.drop("off-topic (no farming words)", (~on_topic).sum())
        df = df[on_topic]
    rep.rows_used = len(df)

    # crop / disease tags where the source has none
    missing = df["crop"].isna()
    if missing.any():
        df.loc[missing, "crop"] = [tag_crop(q, a[:400]) for q, a in zip(df.loc[missing, "question"], df.loc[missing, "answer"])]
    missing = df["disease"].isna()
    if missing.any():
        df.loc[missing, "disease"] = [tag_disease(diseases, q) for q in df.loc[missing, "question"]]

    if src.core == "all":
        core = pd.Series(True, index=df.index)
    elif src.core == "none":
        core = pd.Series(False, index=df.index)
    elif src.core == "agrillm":
        core = _agrillm_core(df)
    else:
        core = src.core(df)

    rows = []
    for idx, rec in zip(df.index, df.itertuples(index=False)):
        lang = rec.language if isinstance(rec.language, str) else "en"
        limit = ENGLISH_MAX if lang in LATIN_LANGS else INDIC_MAX
        parent = stable_id(src.name, rec.question, rec.answer[:200])
        texts = qa_chunks(rec.question, rec.answer, limit)
        for i, text in enumerate(texts):
            rows.append({
                "chunk_id": stable_id(parent, i), "parent_id": parent, "chunk_no": i, "n_chunks": len(texts),
                "text": text, "question": rec.question, "crop": rec.crop, "disease": rec.disease,
                "topic": rec.topic, "language": lang, "region": rec.region, "source": rec.source,
                "license": rec.license, "may_contain_dose": may_contain_dose(text), "official": src.official,
                "page": None, "core": bool(core.loc[idx]), "chars": len(text),
            })
    chunks = pd.DataFrame(rows, columns=COLUMNS).drop_duplicates("chunk_id")
    if src.name in CORE_CAPS:
        chunks["core"] = cap_core(chunks, CORE_CAPS[src.name])
    _finish(chunks, src.name, out, rep)
    return chunks


def _agrillm_core(df: pd.DataFrame) -> pd.Series:
    """Crop-tagged turns with near-duplicate questions removed (cap_core then applies the budget)."""
    tagged = df[df["crop"].notna()]
    norm = tagged["question"].str.lower().str.replace(r"[^a-z0-9 ]+", "", regex=True).str.split().str[:12].str.join(" ")
    return pd.Series(df.index.isin(tagged[~norm.duplicated()].index), index=df.index)


def cap_core(chunks: pd.DataFrame, budget: int) -> pd.Series:
    """Keeps whole answers (all pieces of a parent) in a stable hash order until the chunk budget is used."""
    core = chunks[chunks["core"]]
    sizes = core.groupby("parent_id").size()
    order = sorted(sizes.index, key=lambda p: hashlib.md5(p.encode("utf-8")).hexdigest())
    keep, used = set(), 0
    for parent in order:
        if used + sizes[parent] > budget:
            continue
        keep.add(parent)
        used += sizes[parent]
    return chunks["parent_id"].isin(keep) & chunks["core"]


# --- PDFs ---------------------------------------------------------------------------------------

PDFS = {
    "cibrc_pdf": dict(file="CIBRC_major_uses_of_pesticides_2024.pdf", kind="table", max_chars=CIBRC_MAX,
                      title="CIB&RC: Major uses of pesticides, as on 31.03.2024",
                      source="Central Insecticides Board & Registration Committee (PPQS, Govt. of India)",
                      license="Government of India publication", topic="pesticide_registry"),
    "icar_pdf": dict(file="ICAR_biopesticide_technologies.pdf", kind="prose", max_chars=PROSE_MAX,
                     title="ICAR: Biopesticide technologies", source="Indian Council of Agricultural Research",
                     license="Government of India publication", topic="biopesticides"),
}

# CIB&RC "major uses" table: a product line ("Beauveria bassiana 1.15% WP (1x108 /gm min) Accession No ...")
# is followed by its rows ("Tomato Fruit borer ..." then "- 2.0 500 -"). Rows belong to the last product
# seen, also across page breaks. A chunk is always one product + some of its rows.
FORMULATION = re.compile(
    r"\d+(?:\.\d+)?\s*%\s*(?:w/w|w/v|WP|SC|GR|AS|EC|SL|WG|WDG|DP|CS|SP|OD|Liquid|flowable|Min\b)", re.IGNORECASE)
PRODUCT_TAIL = re.compile(r"^(?:Accession|Strain|IU/|NAIMCC|ITCC|MTCC|NBAIR|NCIM|\(?\d{3,}\)?\.?$|[A-Z]{2,}[-–]\S*\d)")
TABLE_NOISE = re.compile(
    r"^(?:\d{1,3}|crop\b.*common name.*|target organism|dosage\s*/ha.*|formulation\s+method.*|"
    r".*page no\.?.*|s\.?\s?no\.?.*|-+)$", re.IGNORECASE)
NOT_PRODUCT_START = re.compile(r"^(?:treat|apply|mix|and|or|with|spray|soil|seed|the|@)\b", re.IGNORECASE)
CIBRC_LEGEND = "Columns: crop, target pest, dosage per ha (a.i. and formulation), water (L/ha), waiting period (days)."


def is_product_line(line: str) -> bool:
    text = line.strip()
    return (bool(text) and text[0].isupper() and "@" not in text and not NOT_PRODUCT_START.match(text)
            and FORMULATION.search(text) is not None and not text.startswith("-"))


@lru_cache
def _row_start() -> re.Pattern:
    names = sorted((k for k in _crop_lookup() if len(k) >= 3), key=len, reverse=True)
    return re.compile(r"^(?:" + "|".join(re.escape(n) for n in names) + r")s?\b", re.IGNORECASE)


def parse_cibrc(pages: Iterable[tuple[int, str]]) -> list[dict]:
    """[{product, page, rows: [row text, ...]}] in document order."""
    products: list[dict] = []
    current: dict | None = None
    row: list[str] = []
    absorbing = False

    def close_row():
        if current is not None and row:
            current["rows"].append(" ".join(row))
        row.clear()

    for page_no, text in pages:
        for raw in text.splitlines():
            line = re.sub(r"\s+", " ", raw).strip()
            if not line or TABLE_NOISE.match(line):
                continue
            if is_product_line(line):
                close_row()
                current = {"product": line, "page": page_no, "rows": []}
                products.append(current)
                absorbing = True
                continue
            if absorbing and PRODUCT_TAIL.match(line):
                current["product"] += " " + line
                continue
            absorbing = False
            if current is None:
                continue  # contents pages before the first product
            if _row_start().match(line) and row and not row[-1].endswith(("(", ",", "&", "and")):
                close_row()
            row.append(line)
            if line.startswith("- ") or re.match(r"^-\s*\d", line) or line in ("NA", "N.A."):
                close_row()
    close_row()
    return [p for p in products if p["rows"]]


# ICAR biopesticide book: one technology per page or two. Its "6. Shatpada Armour" title sits on the same
# page as its bullets (" y ..."), usually after them, so blocks are built page by page: a page with a title
# closes the block (pages without a title before it are its continuation). Pages with several titles are the
# table of contents and are skipped.
ICAR_TITLE = re.compile(r"^\d{1,3}\.\s+[A-Z][\w .,&()'’-]{2,80}$")
ICAR_NOISE = re.compile(r"^(?:ICAR TECHNOLOGIES:.*|[ivxlc]+|\d{1,3}|Control\s*Treated)$", re.IGNORECASE)


def _icar_page(text: str) -> tuple[list[str], list[str]]:
    lines: list[str] = []
    titles: list[str] = []
    for raw in text.splitlines():
        bullet = raw.lstrip().startswith(("y ", "\x8a"))
        line = re.sub(r"\s+", " ", raw.replace("\x8a", "–")).strip()
        if not line or ICAR_NOISE.match(line):
            continue
        if bullet and line.startswith("y "):
            line = "• " + line[2:]
        if not bullet and ICAR_TITLE.match(line):
            titles.append(line)
            continue
        if bullet or not lines:
            lines.append(line)
        else:
            lines[-1] += " " + line  # re-join wrapped lines
    return lines, titles


def parse_icar(pages: Iterable[tuple[int, str]]) -> list[dict]:
    blocks: list[dict] = []
    pending: list[str] = []
    pending_page = None
    for page_no, text in pages:
        lines, titles = _icar_page(text)
        if len(titles) > 2:
            continue  # table of contents
        has_bullets = any(line.startswith(("•", "–")) for line in lines)
        if has_bullets and pending and not any(line.startswith("•") for line in pending):
            # prose pages (foreword, contents, intro) before a technology's bullets
            blocks.append({"title": "Introduction", "page": pending_page, "text": "\n".join(pending)})
            pending, pending_page = [], None
        if pending_page is None and lines:
            pending_page = page_no
        pending += lines
        if titles and pending:
            blocks.append({"title": titles[0], "page": pending_page, "text": "\n".join(pending)})
            pending, pending_page = [], None
    if pending:
        blocks.append({"title": "Other", "page": pending_page, "text": "\n".join(pending)})
    return blocks


def read_pdf_pages(path: Path) -> list[tuple[int, str]]:
    from pypdf import PdfReader

    return [(i, page.extract_text() or "") for i, page in enumerate(PdfReader(path).pages, start=1)]


def _pdf_row(name, spec, parent, i, n, text, page, diseases):
    return {
        "chunk_id": stable_id(parent, i), "parent_id": parent, "chunk_no": i, "n_chunks": n,
        "text": text, "question": None, "crop": tag_crop(text), "disease": tag_disease(diseases, text),
        "topic": spec["topic"], "language": "en", "region": "IN", "source": spec["source"],
        "license": spec["license"], "may_contain_dose": may_contain_dose(text), "official": True,
        "page": page, "core": True, "chars": len(text),
    }


def chunk_pdf(name: str, spec: dict, pdf_dir: Path, out: Path, rep: Report, diseases) -> pd.DataFrame | None:
    path = pdf_dir / spec["file"]
    if not path.exists():
        rep.status, rep.notes = "skipped", [f"{spec['file']} not downloaded"]
        return None
    pages = read_pdf_pages(path)
    rep.rows_in = len(pages)
    rows = []
    if spec["kind"] == "table":
        products = parse_cibrc(pages)
        rep.rows_used = len(products)
        for p_no, prod in enumerate(products):
            header = f"Product: {prod['product']}\n{CIBRC_LEGEND}\n"
            budget = max(spec["max_chars"] - len(header), 150)
            groups, current = [], ""
            for r in prod["rows"]:
                r = r if len(r) <= budget else r[: budget - 1] + "…"
                if current and len(current) + 1 + len(r) > budget:
                    groups.append(current)
                    current = r
                else:
                    current = f"{current}\n{r}" if current else r
            if current:
                groups.append(current)
            parent = stable_id(name, p_no, prod["product"])
            for i, g in enumerate(groups):
                rows.append(_pdf_row(name, spec, parent, i, len(groups), header + g, prod["page"], diseases))
        rep.notes.append(f"{len(products)} products from {len(pages)} pages; every chunk names its product")
    else:
        blocks = parse_icar(pages)
        rep.rows_used = len(blocks)
        for b_no, block in enumerate(blocks):
            prefix = f"{block['title']}\n"
            pieces = split_text(block["text"].replace("\n", "\n\n"), spec["max_chars"] - len(prefix))
            parent = stable_id(name, b_no, block["title"])
            for i, piece in enumerate(pieces):
                rows.append(_pdf_row(name, spec, parent, i, len(pieces), prefix + piece, block["page"], diseases))
        rep.notes.append(f"{len(blocks)} technology blocks from {len(pages)} pages")
    chunks = pd.DataFrame(rows, columns=COLUMNS)
    _finish(chunks, name, out, rep)
    return chunks


# --- curated notes ------------------------------------------------------------------------------


def chunk_notes(docs_dir: Path, out: Path, rep: Report) -> pd.DataFrame | None:
    front = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)
    rows = []
    files = sorted(docs_dir.glob("*.md"))
    rep.rows_in = rep.rows_used = len(files)
    for path in files:
        m = front.match(path.read_text(encoding="utf-8"))
        if not m:
            rep.drop("no front matter", 1)
            continue
        meta, body = yaml.safe_load(m.group(1)) or {}, m.group(2)
        topic = meta.get("topic", "general")
        for s_no, section in enumerate(re.split(r"(?m)^##\s+", body)):
            if not section.strip():
                continue
            first, _, rest = section.partition("\n")
            sec_topic = first.strip().lower() if rest else topic
            text = rest if rest else section
            parent = stable_id("notes", path.name, s_no)
            pieces = split_text(text.strip(), PROSE_MAX)
            for i, piece in enumerate(pieces):
                rows.append({
                    "chunk_id": stable_id(parent, i), "parent_id": parent, "chunk_no": i, "n_chunks": len(pieces),
                    "text": piece, "question": None, "crop": normalize_crop(meta.get("crop")),
                    "disease": str(meta.get("disease", "none")), "topic": sec_topic,
                    "language": meta.get("language", "en"), "region": None, "source": meta.get("source"),
                    "license": meta.get("license", "curated summary with citation"),
                    "may_contain_dose": may_contain_dose(piece), "official": False, "page": None, "core": True,
                    "chars": len(piece),
                })
    chunks = pd.DataFrame(rows, columns=COLUMNS)
    _finish(chunks, "curated_notes", out, rep)
    return chunks


# --- offline disease info (spec 3.6) -------------------------------------------------------------


def build_disease_info(data_dir: Path, out: Path) -> tuple[int, str]:
    """One entry per F6 model label from crop-disease-qa: crop, disease and a few answers per section."""
    folder = data_dir / "ixrbhii__crop-disease-qa"
    files = sorted(p for p in folder.rglob("*") if p.suffix in {".parquet", ".csv", ".jsonl"}) if folder.exists() else []
    if not files:
        return 0, "crop-disease-qa not downloaded"
    frames = []
    for p in files:
        frames.append(pd.read_parquet(p) if p.suffix == ".parquet" else
                      pd.read_csv(p) if p.suffix == ".csv" else pd.read_json(p, lines=True))
    df = pd.concat(frames, ignore_index=True)
    label_col = "model_label_name" if "model_label_name" in df else "model_label"
    info: dict[str, dict] = {}
    for label, group in df.dropna(subset=[label_col]).groupby(label_col):
        sections: dict[str, list[str]] = {}
        for cat, sub in group.groupby(group["category"].fillna("general")):
            answers = sub["answer"].dropna().astype(str).str.strip().drop_duplicates().head(3).tolist()
            if answers:
                sections[str(cat)] = answers
        first = group.iloc[0]
        info[str(label)] = {
            "crop": normalize_crop(first.get("crop")), "disease": str(first.get("disease")),
            "sections": sections, "source": "ixrbhii/crop-disease-qa", "license": "CC BY 4.0",
            "note": "Doses: follow the product label and local agriculture officer (N3).",
        }
    out.mkdir(parents=True, exist_ok=True)
    (out / "disease_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False), encoding="utf-8")
    return len(info), f"{len(info)} labels"


# --- driver ---------------------------------------------------------------------------------------


def _finish(chunks: pd.DataFrame, name: str, out: Path, rep: Report) -> None:
    out.mkdir(parents=True, exist_ok=True)
    chunks.to_parquet(out / f"{name}.parquet", index=False)
    rep.chunks = len(chunks)
    rep.core = int(chunks["core"].sum()) if len(chunks) else 0
    if len(chunks):
        multi = chunks[chunks["n_chunks"] > 1]
        pick = pd.concat([chunks.head(1), multi.head(2)]) if len(multi) else chunks.head(3)
        rep.samples = pick[["chunk_id", "chunk_no", "n_chunks", "crop", "disease", "language", "chars",
                            "may_contain_dose", "text"]].to_dict("records")


def run(data_dir: Path, out: Path, only: list[str] | None, max_rows: int | None) -> list[Report]:
    processed = data_dir / "processed"
    diseases = disease_vocab(processed)
    reports: list[Report] = []
    parts: list[Path] = []

    def want(name):
        return not only or name in only

    for src in QA_SOURCES:
        if want(src.name):
            rep = Report(src.name)
            chunk_qa(src, processed, out, rep, diseases, max_rows)
            reports.append(rep)
            print(f"[{rep.status:7}] {rep.name:18} rows={rep.rows_used:>8,} chunks={rep.chunks:>8,} core={rep.core:>7,}",
                  flush=True)
    for name, spec in PDFS.items():
        if want(name):
            rep = Report(name)
            try:
                chunk_pdf(name, spec, data_dir / "reference_docs", out, rep, diseases)
            except Exception as exc:  # a broken PDF should not stop the run
                rep.status, rep.notes = "failed", [f"{type(exc).__name__}: {exc}"]
            reports.append(rep)
            print(f"[{rep.status:7}] {rep.name:18} chunks={rep.chunks:>8,}", flush=True)
    if want("curated_notes"):
        rep = Report("curated_notes")
        chunk_notes(ROOT / "knowledge" / "docs", out, rep)
        reports.append(rep)
    if want("disease_info"):
        n, note = build_disease_info(data_dir, out)
        reports.append(Report("disease_info", chunks=n, status="ok" if n else "skipped", notes=[note]))

    # deploy index: every core chunk from every source file that exists
    for p in sorted(out.glob("*.parquet")):
        if p.name != "chunks_core.parquet":
            parts.append(p)
    core = [pd.read_parquet(p, filters=[("core", "==", True)]) for p in parts]
    core = [c for c in core if len(c)]
    if core:
        core_df = pd.concat(core, ignore_index=True)
        core_df.to_parquet(out / "chunks_core.parquet", index=False)
        print(f"\nCore index: {len(core_df):,} chunks (limit {CORE_LIMIT:,})")
    return reports


def write_report(reports: list[Report], out: Path) -> Path:
    # an --only run updates its sources and keeps the other sources' lines from the last report
    old = out / "_chunk_report.json"
    if old.exists():
        names = {r.name for r in reports}
        try:
            kept = [Report(**r) for r in json.loads(old.read_text(encoding="utf-8")) if r["name"] not in names]
        except (ValueError, TypeError, KeyError):
            kept = []
        order = [s.name for s in QA_SOURCES] + list(PDFS) + ["curated_notes", "disease_info"]
        reports = sorted(kept + reports, key=lambda r: order.index(r.name) if r.name in order else len(order))
    total = sum(r.chunks for r in reports if r.name != "disease_info")
    core = sum(r.core for r in reports)
    lines = ["# Phase 2 chunking report", "", f"Total chunks: {total:,}. Core (deploy) chunks: {core:,}.", "",
             "| Source | Status | Rows used | Chunks | Core | Dropped | Notes |", "|---|---|---:|---:|---:|---|---|"]
    for r in reports:
        dropped = "; ".join(f"{k}: {v:,}" for k, v in r.dropped.items()) or "-"
        lines.append(f"| {r.name} | {r.status} | {r.rows_used:,} | {r.chunks:,} | {r.core:,} | {dropped} | "
                     f"{'; '.join(r.notes) or '-'} |")
    for r in reports:
        for s in r.samples:
            lines += ["", f"### {r.name}: chunk {s['chunk_no'] + 1} of {s['n_chunks']} ({s['chars']} chars)", "",
                      f"crop={s['crop']} disease={s['disease']} language={s['language']} "
                      f"may_contain_dose={s['may_contain_dose']} id={s['chunk_id']}", "", "```", s["text"], "```"]
    path = out / "_chunk_report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out / "_chunk_report.json").write_text(json.dumps([r.__dict__ for r in reports], indent=1, default=str,
                                                       ensure_ascii=False), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=DATA_DIR)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--max-rows", type=int)
    args = ap.parse_args(argv)
    out = args.out_dir or args.data_dir / "processed" / "chunks"
    reports = run(args.data_dir, out, args.only, args.max_rows)
    print(f"Report: {write_report(reports, out)}")
    return 1 if any(r.status == "failed" for r in reports) else 0


if __name__ == "__main__":
    sys.exit(main())

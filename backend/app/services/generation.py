"""Phase 5: short, sourced answers written by Groq only from the retrieved chunks.

- Key from GROQ_API_KEY (.env), never in code (N7).
- Cache by (question, crop, language); one retry on 429; daily token budget.
- Any answer that cites no retrieved source is rejected.
- When Groq can't answer (no key, 429, error, budget, no citation) the top chunks are shown with sources.
"""
from __future__ import annotations

import hashlib
import re
import time
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AnswerCache, LlmUsage
from app.services import guardrails
from app.services.rules import load_rules

_SCRIPTS = [("hi", r"[ऀ-ॿ]"), ("bn", r"[ঀ-৿]"), ("pa", r"[਀-੿]"),
            ("gu", r"[઀-૿]"), ("or", r"[଀-୿]"), ("ta", r"[஀-௿]"),
            ("te", r"[ఀ-౿]"), ("kn", r"[ಀ-೿]"), ("ml", r"[ഀ-ൿ]"),
            ("ur", r"[؀-ۿ]")]
_CITE = re.compile(r"\[(\d{1,2})\]")
# Other ways models mark sources: [1, 2], [1-3], 【1】, 【1†source】, (Source 1), Source 2, [Source 3]
_CITE_VARIANTS = [
    re.compile(r"\[\s*(?:sources?\s*)?(\d{1,2}(?:\s*[,–\-]\s*\d{1,2})+)\s*\]", re.IGNORECASE),
    re.compile(r"【\s*(\d{1,2})[^】]*】"),
    re.compile(r"\[\s*sources?\s*(\d{1,2})\s*\]", re.IGNORECASE),
    re.compile(r"\(\s*sources?\s*(\d{1,2})\s*\)", re.IGNORECASE),
]
_INDIC_DIGITS = str.maketrans("०१२३४५६७८९০১২৩৪৫৬৭৮৯౦౧౨౩౪౫౬౭౮౯", "0123456789" * 3)


def normalize_citations(text: str) -> str:
    """Rewrites citation variants to [n] so the source check and the app see one format."""
    text = text.translate(_INDIC_DIGITS)

    def expand(m: re.Match) -> str:
        nums = []
        for part in re.split(r"\s*,\s*", m.group(1)):
            bounds = re.split(r"\s*[–\-]\s*", part)
            if len(bounds) == 2 and all(b.isdigit() for b in bounds) and int(bounds[0]) <= int(bounds[1]) <= 20:
                nums += list(range(int(bounds[0]), int(bounds[1]) + 1))
            elif part.strip().isdigit():
                nums.append(int(part))
        return "".join(f"[{n}]" for n in nums)

    text = _CITE_VARIANTS[0].sub(expand, text)
    for pattern in _CITE_VARIANTS[1:]:
        text = pattern.sub(lambda m: f"[{m.group(1)}]", text)
    return text
_transport: httpx.BaseTransport | None = None  # tests inject httpx.MockTransport


class GroqError(Exception):
    def __init__(self, status: str, detail: str = ""):
        super().__init__(f"{status}: {detail}")
        self.status = status
        self.detail = detail


def set_transport(transport: httpx.BaseTransport | None) -> None:
    global _transport
    _transport = transport


def detect_language(text: str) -> str:
    for code, pattern in _SCRIPTS:
        if re.search(pattern, text):
            return code
    return "en"


def cache_key(question: str, crop: str | None, language: str) -> str:
    norm = " ".join(re.sub(r"[^\w\s]", " ", question.lower()).split())
    return hashlib.sha256(f"{norm}|{crop or ''}|{language}".encode()).hexdigest()


# --- prompt -------------------------------------------------------------------------------------

SYSTEM = """You are AgriSense, a farm advisor for small farmers in India.
Rules:
1. Answer ONLY from the numbered sources below. If they do not answer the question, say you don't know and suggest asking the local Krishi Vigyan Kendra (KVK) or agriculture officer.
2. End every bullet or sentence with the number of the source it comes from, in square brackets with plain digits, like [1] or [2][3]. Use this exact format in every language. An answer without [n] marks is thrown away.
3. For pest or disease control, list organic and non-chemical options first, then chemical options, with safety notes (protective gear, waiting period before harvest).
4. Never give a pesticide or fertilizer dose unless the same dose is in a source, and then say "as per the label or official guidance".
5. Write in {language}. Use simple words, short sentences, at most 6 bullet points or 120 words.
6. Use the plot details only to make the advice specific; do not invent readings."""


def plot_summary(ctx) -> str:
    """A few lines about the plot (PlotContext from Phase 4), kept short to save tokens."""
    if ctx is None:
        return "No plot selected."
    parts = [f"Plot: {ctx.plot.name}, soil {ctx.plot.soil_type or 'unknown'}, {ctx.plot.area_hectares:.2f} ha, "
             f"irrigation {ctx.plot.irrigation_source or 'unknown'}."]
    if ctx.crop:
        stage = f", {ctx.stage.name} stage (day {ctx.stage.day})" if ctx.stage else ""
        parts.append(f"Crop: {ctx.crop}{stage}.")
    r = ctx.latest
    if r is not None:
        vals = [f"{label} {getattr(r, f)}{unit}" for f, label, unit in
                (("soil_moisture", "soil moisture", "%"), ("air_temp", "air", " °C"), ("humidity", "humidity", "%"),
                 ("ph", "pH", "")) if getattr(r, f) is not None]
        parts.append("Latest reading: " + ", ".join(vals) + ".")
    rain = sum(d.rain_mm for d in ctx.forecast.days[:3])
    if ctx.forecast.days:
        parts.append(f"Rain forecast next 3 days: {rain:.0f} mm.")
    return " ".join(parts)


def build_messages(question: str, language: str, chunks: list[dict], plot_text: str) -> list[dict]:
    cfg = load_rules("generation")
    lang_name = cfg["languages"].get(language, "English")
    lines = []
    for i, c in enumerate(chunks[: cfg["chunks_in_prompt"]], 1):
        text = c["text"].strip()
        if len(text) > cfg["chunk_chars"]:
            text = text[: cfg["chunk_chars"]].rsplit(" ", 1)[0] + " …"
        tag = "official" if c.get("official") else c.get("source") or "unknown"
        lines.append(f"[{i}] ({tag}) {text}")
    user = (f"{plot_text}\n\nSources:\n" + "\n\n".join(lines) + f"\n\nFarmer's question: {question}\n\n"
            f"Answer in {lang_name}, and put the source number like [1] after each point.")
    return [{"role": "system", "content": SYSTEM.format(language=lang_name)}, {"role": "user", "content": user}]


# --- Groq call ----------------------------------------------------------------------------------


def call_groq(messages: list[dict]) -> tuple[str, dict, int]:
    """Returns (text, usage, latency_ms). One retry on 429. Raises GroqError."""
    cfg = load_rules("generation")
    key = get_settings().groq_api_key
    if key is None or not key.get_secret_value().strip():
        raise GroqError("no_key", "GROQ_API_KEY is not set")
    body = {"model": cfg["model"], "messages": messages, "temperature": cfg["temperature"],
            "max_completion_tokens": cfg["max_completion_tokens"], "reasoning_effort": cfg["reasoning_effort"],
            "include_reasoning": False}
    headers = {"Authorization": f"Bearer {key.get_secret_value().strip()}"}
    started = time.perf_counter()
    with httpx.Client(base_url=cfg["base_url"], timeout=cfg["timeout_s"], transport=_transport) as client:
        for attempt in range(2):
            try:
                resp = client.post("/chat/completions", json=body, headers=headers)
            except httpx.HTTPError as exc:
                raise GroqError("error", type(exc).__name__) from exc
            if resp.status_code == 429 and attempt == 0:
                try:
                    wait = float(resp.headers.get("retry-after", cfg["retry_backoff_s"]))
                except ValueError:
                    wait = cfg["retry_backoff_s"]
                time.sleep(min(wait, cfg["retry_max_wait_s"]))
                continue
            break
    latency = int((time.perf_counter() - started) * 1000)
    if resp.status_code == 429:
        raise GroqError("rate_limited", resp.headers.get("retry-after", ""))
    if resp.status_code >= 400:
        raise GroqError("error", f"HTTP {resp.status_code}")
    data = resp.json()
    choice = data["choices"][0]
    text = (choice["message"].get("content") or "").strip()
    if not text and choice.get("finish_reason") == "length":
        # gpt-oss spent the whole completion budget on reasoning
        raise GroqError("truncated", f"tokens {(data.get('usage') or {}).get('total_tokens')}")
    return text, data.get("usage") or {}, latency


# --- answer -------------------------------------------------------------------------------------


def tokens_today(db: Session, now: datetime) -> int:
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return int(db.scalar(select(func.coalesce(func.sum(LlmUsage.total_tokens), 0))
                         .where(LlmUsage.created_at >= start)) or 0)


def usage_report(db: Session, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    cfg = load_rules("generation")
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    rows = db.execute(select(LlmUsage.status, func.count(), func.coalesce(func.sum(LlmUsage.total_tokens), 0))
                      .where(LlmUsage.created_at >= start).group_by(LlmUsage.status)).all()
    by_status = {s: {"requests": n, "tokens": int(t)} for s, n, t in rows}
    ok = db.execute(select(func.count(), func.avg(LlmUsage.total_tokens))
                    .where(LlmUsage.status == "ok", LlmUsage.total_tokens > 0)).one()
    used = sum(v["tokens"] for v in by_status.values())
    avg = round(float(ok[1]), 1) if ok[1] is not None else None
    return {"date_utc": start.date().isoformat(), "tokens_today": used, "daily_budget": cfg["daily_token_budget"],
            "remaining_today": max(0, cfg["daily_token_budget"] - used), "by_status": by_status,
            "answers_all_time": ok[0], "avg_tokens_per_answer": avg, "target_avg_tokens": cfg["target_avg_tokens"],
            "within_target": avg is None or avg < cfg["target_avg_tokens"]}


def prompt_guard_score(text: str) -> float | None:
    """Groq Llama Prompt Guard 2: probability that the text is a prompt attack. None if unavailable."""
    c = guardrails.cfg()["prompt_guard"]
    key = get_settings().groq_api_key
    if not c["enabled"] or key is None or not key.get_secret_value().strip():
        return None
    try:
        with httpx.Client(base_url=load_rules("generation")["base_url"], timeout=10, transport=_transport) as client:
            resp = client.post("/chat/completions", headers={"Authorization": f"Bearer {key.get_secret_value().strip()}"},
                               json={"model": c["model"], "messages": [{"role": "user", "content": text}]})
        if resp.status_code != 200:
            return None
        return float(resp.json()["choices"][0]["message"]["content"].strip())
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        return None


def _sources(chunks: list[dict]) -> list[dict]:
    return [{"n": i, "chunk_id": c["chunk_id"], "source": c["source"], "url": c["url"], "official": c.get("official"),
             "organic": c.get("organic"), "score": c.get("score"), "excerpt": c["text"][:300],
             "text": c["text"] if c.get("official") else guardrails.sanitize_chunk(c["text"], False)}
            for i, c in enumerate(chunks, 1)]


def _fallback(search: dict, language: str, reason: str, note: str) -> dict:
    n = load_rules("generation")["fallback_chunks"]
    chunks = search["results"][:n]
    return {"question": search["question"], "mode": "sources_only", "fallback_reason": reason, "message": note,
            "answer": None, "language": language, "sources": _sources(chunks), "cited": [],
            "chunks": [{"n": i, "text": guardrails.sanitize_chunk(c["text"], bool(c.get("official"))),
                        "source": c["source"], "url": c["url"], "official": bool(c.get("official"))}
                       for i, c in enumerate(chunks, 1)],
            "dose_note": search.get("dose_note"), "tokens": 0, "disclaimer": guardrails.disclaimer()}


FALLBACK_NOTES = {
    "no_key": "AI answers are switched off right now. Here is what the knowledge base says, with sources.",
    "rate_limited": "The AI service is busy. Here is what the knowledge base says, with sources.",
    "budget": "Today's free AI limit is used up. Here is what the knowledge base says, with sources.",
    "error": "The AI service is not reachable. Here is what the knowledge base says, with sources.",
    "truncated": "The AI answer was cut off. Here is what the knowledge base says, with sources.",
    "no_answer": "The AI could not answer from the sources. Here is what the knowledge base says, with sources.",
    "rejected_no_source": "The AI answer did not cite a source, so it was not shown. Here are the sources instead.",
}


def answer(db: Session, search: dict, language: str | None = None, plot_text: str = "No plot selected.",
           now: datetime | None = None) -> dict:
    """search = knowledge.search(...) output. Never raises for Groq problems: falls back to sources."""
    now = now or datetime.now(timezone.utc)
    cfg = load_rules("generation")
    question = search["question"]
    language = language or detect_language(question)
    if not search["found"]:
        return {"question": question, "mode": "not_found", "answer": None, "message": search.get("message"),
                "language": language, "sources": [], "cited": [], "tokens": 0}

    key = cache_key(question, search.get("crop"), language)
    cached = db.get(AnswerCache, key)
    if cached is not None:
        created = cached.created_at if cached.created_at.tzinfo else cached.created_at.replace(tzinfo=timezone.utc)
        if now - created < timedelta(hours=cfg["cache_hours"]):
            return {**cached.response, "mode": "cached", "tokens": 0}
        db.delete(cached)
        db.flush()

    def log(status: str, usage: dict | None = None, latency: int = 0) -> None:
        usage = usage or {}
        db.add(LlmUsage(created_at=now, model=cfg["model"], status=status, latency_ms=latency, question_key=key,
                        prompt_tokens=int(usage.get("prompt_tokens") or 0),
                        completion_tokens=int(usage.get("completion_tokens") or 0),
                        total_tokens=int(usage.get("total_tokens") or 0)))
        db.commit()

    if tokens_today(db, now) >= cfg["daily_token_budget"]:
        log("budget")
        return _fallback(search, language, "budget", FALLBACK_NOTES["budget"])

    chunks = search["results"][: cfg["chunks_in_prompt"]]
    messages = build_messages(question, language, chunks, plot_text)
    try:
        text, usage, latency = call_groq(messages)
    except GroqError as exc:
        log(exc.status)
        return _fallback(search, language, exc.status, FALLBACK_NOTES.get(exc.status, FALLBACK_NOTES["error"]))

    text = normalize_citations(text)
    cited = sorted({int(n) for n in _CITE.findall(text) if 1 <= int(n) <= len(chunks)})
    if not cited:
        log("rejected_no_source", usage, latency)
        return _fallback(search, language, "rejected_no_source", FALLBACK_NOTES["rejected_no_source"])
    official_texts = [chunks[n - 1]["text"] for n in cited if chunks[n - 1].get("official")]
    checked = guardrails.sanitize(text, official_texts, treatment=search.get("treatment_question", True))
    if checked.no_answer:
        log("no_answer", usage, latency)
        return _fallback(search, language, "no_answer", FALLBACK_NOTES["no_answer"])
    cited = sorted({int(n) for n in _CITE.findall(checked.text) if 1 <= int(n) <= len(chunks)})
    if not cited:  # the guardrails removed every cited point
        log("rejected_no_source", usage, latency)
        return _fallback(search, language, "rejected_no_source", FALLBACK_NOTES["rejected_no_source"])
    log("ok", usage, latency)
    response = {"question": question, "mode": "generated", "answer": checked.text, "language": language,
                "sources": _sources(chunks), "cited": cited, "dose_note": search.get("dose_note"),
                "safety_notes": checked.notes, "guardrail_removed": checked.removed,
                "disclaimer": guardrails.disclaimer(),
                "model": cfg["model"], "tokens": int(usage.get("total_tokens") or 0)}
    db.add(AnswerCache(key=key, question=question, crop=search.get("crop"), language=language, response=response,
                       created_at=now))
    db.commit()
    return response

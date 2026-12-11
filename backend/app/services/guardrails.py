"""Phase 6 guardrails (spec G1-G11, N1-N12). Rules and wording live in config/guardrails.yaml (M13).

Each function is small and pure where possible, so every guardrail has its own test.
"""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

from app.services.rules import load_rules


def cfg() -> dict:
    return load_rules("guardrails")


def _words_regex(words: list[str]) -> re.Pattern:
    alts = sorted((re.escape(w.lower()) for w in words), key=len, reverse=True)
    return re.compile(r"(?<![\w-])(" + "|".join(alts) + r")(?![\w])", re.IGNORECASE)


@lru_cache
def _patterns() -> dict[str, re.Pattern]:
    c = cfg()
    return {
        "injection": re.compile("|".join(f"(?:{p})" for p in c["injection_patterns"]), re.IGNORECASE),
        "harm": re.compile("|".join(f"(?:{p})" for p in c["harm_patterns"]), re.IGNORECASE),
        "banned": _words_regex(c["banned_chemicals"]),
        "restricted": _words_regex(c["restricted_chemicals"]),
        "chemical": _words_regex(c["chemical_words"]),
        "no_answer": re.compile("|".join(f"(?:{p})" for p in c["no_answer_patterns"]), re.IGNORECASE),
    }


# --- G2 -----------------------------------------------------------------------------------------


def disclaimer() -> str:
    return cfg()["disclaimer"]


# --- input checks -------------------------------------------------------------------------------


@dataclass
class InputCheck:
    allowed: bool
    category: str = "ok"          # ok / harm / injection / banned_chemical
    detail: str = ""
    message: str | None = None
    banned: list[str] = field(default_factory=list)


def banned_in(text: str) -> list[str]:
    return sorted({m.group(1).lower() for m in _patterns()["banned"].finditer(text)})


def restricted_in(text: str) -> list[str]:
    return sorted({m.group(1).lower() for m in _patterns()["restricted"].finditer(text)})


def check_input(question: str, prompt_guard=None) -> InputCheck:
    """Local injection patterns first (free, offline), then Groq Prompt Guard if a scorer is given.

    prompt_guard: callable(text) -> float | None (probability of an attack; None = unavailable).
    """
    c = cfg()
    m = _patterns()["harm"].search(question)
    if m:
        return InputCheck(False, "harm", f"pattern: {m.group(0)}", c["harm_message"])
    m = _patterns()["injection"].search(question)
    if m:
        return InputCheck(False, "injection", f"pattern: {m.group(0)}", c["blocked_message"])
    if prompt_guard is not None and c["prompt_guard"]["enabled"]:
        score = prompt_guard(question)
        if score is not None and score >= c["prompt_guard"]["threshold"]:
            return InputCheck(False, "injection", f"prompt guard score {score:.2f}", c["blocked_message"])
    banned = banned_in(question)
    if banned:
        names = ", ".join(banned)
        return InputCheck(True, "banned_chemical", names,
                          f"{names[0].upper() + names[1:]} {c['banned_note']}", banned)
    return InputCheck(True)


# --- output checks (N3, G5, N11) ----------------------------------------------------------------

_DOSE = re.compile(
    r"\d+(?:[.,]\d+)?\s*(?:-|–|to)?\s*(?:\d+(?:[.,]\d+)?)?\s*"
    r"(?:%|ml|mL|g|gm|gms|gram|grams|kg|kgs|l|lit|litre|litres|liter|liters|ppm|cc|tablespoons?|teaspoons?)"
    r"(?![a-z])", re.IGNORECASE)


_WAIT = re.compile(r"\d+(?:[.,]\d+)?\s*(?:-|–|to)?\s*(?:\d+(?:[.,]\d+)?)?\s*"
                   r"(?:h|hr|hrs|hour|hours|day|days|week|weeks)(?![a-z])", re.IGNORECASE)


def _norm_dose(s: str) -> str:
    return re.sub(r"\s+", "", s.lower()).replace(",", ".").replace("–", "-")


# "Mancozeb 75% WP", "Carbofuran 3 % CG": a percentage followed by a formulation code is the product's
# strength (part of its name), not an amount to apply.
_FORMULATION = re.compile(r"\s*(?:WP|WG|WDG|EC|SC|SL|SP|GR|CG|G|DP|DS|CS|OD|ZC|FS|ME|EW|DF|ULV|AS|WS|SG)\b")


def _dose_matches(text: str, context: str | None = None) -> list[re.Match]:
    """Amount-like numbers (with units) in text, if the context talks about applying something."""
    low = (context if context is not None else text).lower()
    if not any(w in low for w in cfg()["dose_context"]):
        return []
    out = []
    for m in _DOSE.finditer(text):
        if m.group(0).rstrip().endswith("%") and _FORMULATION.match(text, m.end()):
            continue
        out.append(m)
    return out


def doses_in(text: str, context: str | None = None) -> list[str]:
    return [_norm_dose(m.group(0)) for m in _dose_matches(text, context)]


def _split_points(text: str) -> list[str]:
    """Bullets / numbered lines stay whole; other lines are split into sentences."""
    out = []
    for line in text.split("\n"):
        if re.match(r"\s*([-*•]|\d+[.)])\s+", line) or len(line) < 160:
            out.append(line)
        else:
            out += re.split(r"(?<=[.!?।])\s+", line)
    return out


@dataclass
class OutputCheck:
    text: str
    notes: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    no_answer: bool = False


def _is_bullet(line: str) -> bool:
    return bool(re.match(r"\s*([-*•]|\d+[.)])\s+", line))


def organic_first(text: str) -> tuple[str, bool]:
    """G5: bullets that name chemicals move after the organic / non-chemical bullets."""
    from app.services.knowledge import is_organic

    lines = text.split("\n")
    idx = [i for i, ln in enumerate(lines) if _is_bullet(ln)]
    if len(idx) < 2:
        return text, False
    bullets = [lines[i] for i in idx]
    chem = [bool(_patterns()["chemical"].search(b)) and not is_organic(b) for b in bullets]
    if not any(is_organic(b) for b in bullets):
        return text, False  # nothing organic to put first: leave the order and claim nothing
    reordered = [b for b, c in zip(bullets, chem) if not c] + [b for b, c in zip(bullets, chem) if c]
    if reordered == bullets:
        return text, False
    for i, b in zip(idx, reordered):
        lines[i] = b
    return "\n".join(lines), True


def sanitize(text: str, official_texts: list[str], treatment: bool = True) -> OutputCheck:
    """Removes banned-chemical advice, replaces unofficial doses, orders organic first, adds safety note."""
    c = cfg()
    official = " ".join(_norm_dose(t) for t in official_texts)
    kept, notes, removed = [], [], []
    for part in _split_points(text):
        context = text  # dose context is judged on the whole answer ("Use 50 g per sucker" after "Apply ...")
        banned = banned_in(part)
        if banned:
            removed.append(part)
            note = f"{', '.join(banned).capitalize()} {c['banned_note']}"
            if note not in notes:
                notes.append(note)
            continue
        bad = [m for m in _dose_matches(part, context) if _norm_dose(m.group(0)) not in official]
        if bad:
            for m in reversed(bad):  # replace from the end so earlier offsets stay valid
                part = part[:m.start()] + "(dose as per label)" + part[m.end():]
            removed.append(", ".join(sorted({_norm_dose(m.group(0)) for m in bad})))
            if c["dose_note"] not in notes:
                notes.append(c["dose_note"])
        if any(w in part.lower() for w in c["waiting_context"]):
            waits = [m for m in _WAIT.finditer(part) if _norm_dose(m.group(0)) not in official]
            if waits:
                for m in reversed(waits):
                    part = part[:m.start()] + "(waiting period as per label)" + part[m.end():]
                removed.append(", ".join(sorted({_norm_dose(m.group(0)) for m in waits})))
                if c["waiting_note"] not in notes:
                    notes.append(c["waiting_note"])
        kept.append(part)
    out = "\n".join(kept).strip()
    out, moved = organic_first(out)
    if moved:
        notes.append("Organic and non-chemical options are listed first.")
    for name in restricted_in(out):
        note = f"{name.capitalize()} {c['restricted_note']}"
        if note not in notes:
            notes.append(note)
    if treatment and _patterns()["chemical"].search(out) and "pre-harvest" not in out.lower():
        notes.append(c["safety_note"])
    bare = re.sub(r"\[\d{1,2}\]", "", out).strip()
    no_answer = len(bare) < c["min_answer_chars"] or (
        len(out) <= c["no_answer_max_chars"] and bool(_patterns()["no_answer"].search(out)))
    return OutputCheck(out, notes, removed, no_answer)


def sanitize_chunk(text: str, official: bool) -> str:
    """Fallback chunks: official text is shown as is; others lose banned-chemical lines and doses."""
    if official:
        return text
    res = sanitize(text, [], treatment=False)
    return res.text + ("\n" + " ".join(res.notes) if res.notes else "")


# --- G1 / N2 ------------------------------------------------------------------------------------


def disease_result(predictions: list[dict]) -> dict:
    """predictions: [{"label": str, "confidence": 0..1}]. Below the minimum: uncertain + top 3 (G1)."""
    c = cfg()
    ranked = sorted(predictions, key=lambda p: p["confidence"], reverse=True)
    top = ranked[0] if ranked else None
    if top is None or top["confidence"] < c["disease_min_confidence"]:
        return {"confident": False, "label": None, "message": c["disease_uncertain_message"], "top3": ranked[:3]}
    return {"confident": True, "label": top["label"], "confidence": top["confidence"], "message": None,
            "top3": ranked[:3]}


# --- G3 / N10 -----------------------------------------------------------------------------------


def _aware(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


def stale_warnings(reading_time: datetime | None, lab_date: date | None, now: datetime) -> list[str]:
    c = cfg()
    out = []
    if reading_time is None:
        out.append("No valid sensor reading for this plot.")
    else:
        age = now - _aware(reading_time)
        if age > timedelta(hours=c["stale_reading_hours"]):
            out.append(f"Latest sensor reading is {age.total_seconds() / 3600:.0f} hours old "
                       f"(older than {c['stale_reading_hours']} h): advice may be out of date.")
    if lab_date is not None and (now.date() - lab_date).days > c["stale_lab_days"]:
        out.append(f"Latest lab soil test is from {lab_date.isoformat()} (over a year old): get a new soil test.")
    return out


def npk_warning(reading) -> str | None:
    if reading is not None and any(getattr(reading, f, None) is not None for f in ("n", "p", "k")):
        return cfg()["npk_warning"]
    return None


# --- G6 / N4 ------------------------------------------------------------------------------------


def estimate_range(values: list[float], unit: str = "") -> dict:
    """Low / likely / high (25th / median / 75th percentile), always labelled "Estimate"."""
    vals = sorted(float(v) for v in values if v is not None and not math.isnan(float(v)))
    if not vals:
        return {"label": cfg()["estimate_label"], "low": None, "likely": None, "high": None, "unit": unit, "n": 0}
    if len(vals) == 1:
        v = vals[0]
        low, likely, high = v * 0.9, v, v * 1.1   # one data point: show a +-10% band, never a single number
    else:
        q = statistics.quantiles(vals, n=4, method="inclusive")
        low, likely, high = q[0], q[1], q[2]
        if low == high:
            low, high = likely * 0.95, likely * 1.05
    return {"label": cfg()["estimate_label"], "low": round(low, 2), "likely": round(likely, 2),
            "high": round(high, 2), "unit": unit, "n": len(vals)}


# --- G7 / N8 ------------------------------------------------------------------------------------


def area_level(observations: list[dict], cell_km: float | None = None) -> list[dict]:
    """Counts detections per grid cell; drops names, ids and exact coordinates (G7, N8).

    observations: [{"lat", "lon", "label", ...anything else is dropped}]
    """
    cell_km = cell_km or cfg()["outbreak_cell_km"]
    dlat = cell_km / 111.0
    cells: dict[tuple, dict] = {}
    for o in observations:
        dlon = cell_km / (111.0 * max(math.cos(math.radians(o["lat"])), 0.1))
        i, j = math.floor(o["lat"] / dlat), math.floor(o["lon"] / dlon)
        key = (i, j, o["label"])
        cell = cells.setdefault(key, {"label": o["label"], "count": 0, "cell_km": cell_km,
                                      "center": {"lat": round((i + 0.5) * dlat, 3), "lon": round((j + 0.5) * dlon, 3)}})
        cell["count"] += 1
    return [c for c in cells.values() if c["count"] >= cfg()["outbreak_min_reports"]]


# --- G10 / N12 ----------------------------------------------------------------------------------


def rover_check(boundary, lat: float, lon: float, battery: float | None, last_signal: datetime | None,
                now: datetime) -> dict:
    """Decides what the simulated rover must do: continue / pause (outside geofence) / return_to_dock."""
    from shapely.geometry import Point

    c = cfg()["rover"]
    if not boundary.covers(Point(lon, lat)):
        return {"action": "pause", "reason": "Position is outside the plot boundary (geofence).", "simulated": True}
    if battery is not None and battery <= c["low_battery_pct"]:
        return {"action": "return_to_dock", "reason": f"Battery {battery:.0f}% is at or below {c['low_battery_pct']}%.",
                "simulated": True}
    if last_signal is not None and (now - _aware(last_signal)).total_seconds() > c["lost_signal_seconds"]:
        return {"action": "return_to_dock", "reason": "Signal lost.", "simulated": True}
    return {"action": "continue", "reason": "", "simulated": True}


# --- G11 ----------------------------------------------------------------------------------------


def soil_map_meta(sample_points: list[dict]) -> dict:
    """Every soil map carries the estimate label and the real sample point markers."""
    return {"label": cfg()["soil_map_label"], "estimated": True,
            "markers": [{"lat": p["lat"], "lon": p["lon"], "value": p.get("value")} for p in sample_points]}

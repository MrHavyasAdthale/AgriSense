"""Phase 5: ask a farming question, get a short sourced answer (or sourced chunks as a fallback)."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Plot
from datetime import datetime, timezone

from app.services import generation, guardrails, knowledge
from app.services.plot_context import build_context

router = APIRouter(prefix="/api/ask", tags=["ask"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    plot_id: str | None = None
    crop: str | None = None
    language: str | None = Field(default=None, max_length=8)  # default: detected from the question's script


def run_ask(db: Session, question: str, crop: str | None = None, language: str | None = None, ctx=None) -> dict:
    """The whole Phase 5 + 6 flow: input guard, search, Groq answer with output guard, plot warnings."""
    check = guardrails.check_input(question, prompt_guard=generation.prompt_guard_score)
    language = language or generation.detect_language(question)
    if not check.allowed:
        return {"question": question, "mode": "blocked", "reason": check.category, "message": check.message,
                "answer": None, "language": language, "sources": [], "cited": [], "tokens": 0}
    if check.category == "banned_chemical":
        return {"question": question, "mode": "banned_chemical", "message": check.message, "answer": None,
                "banned": check.banned, "language": language, "sources": [], "cited": [], "tokens": 0,
                "disclaimer": guardrails.disclaimer()}
    found = knowledge.search(question, crop=crop or (ctx.crop if ctx else None))
    out = generation.answer(db, found, language=language, plot_text=generation.plot_summary(ctx))
    if ctx is not None:  # G3 / N10 warnings travel with plot-specific answers
        warnings = guardrails.stale_warnings(ctx.latest.timestamp if ctx.latest else None,
                                             ctx.lab_test.date if ctx.lab_test else None, datetime.now(timezone.utc))
        npk = guardrails.npk_warning(ctx.latest)
        out["warnings"] = warnings + ([npk] if npk else [])
    return out


@router.post("")
def ask(req: AskRequest, db: Session = Depends(get_db)) -> dict:
    ctx = None
    if req.plot_id:
        plot = db.get(Plot, req.plot_id)
        if plot is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found")
        ctx = build_context(db, plot)
    try:
        return run_ask(db, req.question, crop=req.crop, language=req.language, ctx=ctx)
    except HTTPException:
        raise
    except Exception as exc:
        if "collection" in str(exc).lower() or "connect" in str(exc).lower():
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Knowledge base unavailable: {exc}") from exc
        raise


@router.get("/usage")
def usage(db: Session = Depends(get_db)) -> dict:
    """Tokens used today against the free daily limit, and average tokens per answer."""
    return generation.usage_report(db)

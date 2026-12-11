"""Phase 5: ask a farming question, get a short sourced answer (or sourced chunks as a fallback)."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Plot
from app.services import generation, knowledge
from app.services.plot_context import build_context

router = APIRouter(prefix="/api/ask", tags=["ask"])


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    plot_id: str | None = None
    crop: str | None = None
    language: str | None = Field(default=None, max_length=8)  # default: detected from the question's script


@router.post("")
def ask(req: AskRequest, db: Session = Depends(get_db)) -> dict:
    ctx, crop = None, req.crop
    if req.plot_id:
        plot = db.get(Plot, req.plot_id)
        if plot is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found")
        ctx = build_context(db, plot)
        crop = crop or ctx.crop
    try:
        found = knowledge.search(req.question, crop=crop)
    except Exception as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Knowledge base unavailable: {exc}") from exc
    return generation.answer(db, found, language=req.language, plot_text=generation.plot_summary(ctx))


@router.get("/usage")
def usage(db: Session = Depends(get_db)) -> dict:
    """Tokens used today against the free daily limit, and average tokens per answer."""
    return generation.usage_report(db)

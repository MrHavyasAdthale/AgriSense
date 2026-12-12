"""Phase 4 knowledge search endpoint."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import Plot
from app.services import knowledge

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


class SearchRequest(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    plot_id: str | None = None     # uses the plot's current crop as the crop filter
    crop: str | None = None        # overrides the plot's crop
    disease: str | None = None
    topic: str | None = None
    k: int = Field(default=5, ge=1, le=20)


@router.post("/search")
def search(req: SearchRequest, db: Session = Depends(get_db)) -> dict:
    crop = req.crop
    if crop is None and req.plot_id:
        plot = db.get(Plot, req.plot_id)
        if plot is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Plot not found")
        crop = plot.current_crop
    try:
        return knowledge.search(req.question, crop=crop, disease=req.disease, topic=req.topic, k=req.k)
    except Exception as exc:  # Chroma down or collection missing
        if exc.__class__.__name__ in {"NotFoundError", "InvalidCollectionException", "ConnectionError"} \
                or "does not exist" in str(exc) or "Could not connect" in str(exc):
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"Knowledge base unavailable: {exc}") from exc
        raise

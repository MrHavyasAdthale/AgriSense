from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def health(request: Request, db: Session = Depends(get_db)) -> dict:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    listener = getattr(request.app.state, "mqtt", None)
    return {
        "status": "ok" if db_ok else "degraded",
        "database": db_ok,
        "mqtt": "disabled" if listener is None else ("connected" if listener.connected else "connecting"),
    }

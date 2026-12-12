"""F8 Demo Control Panel endpoints (admin / demo only; switched off with DEMO_MODE=false)."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.services import demo
from app.services.rules import load_rules

router = APIRouter(prefix="/api/demo", tags=["demo"])


def demo_enabled() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Demo controls are switched off")


class ScenarioRequest(BaseModel):
    scenario: str
    on: bool = True
    plot_id: str | None = None


@router.get("/state")
def state(db: Session = Depends(get_db)) -> dict:
    """Polled by the simulators every tick, and by the app's Demo Control Panel."""
    return {**demo.get_state(db), "available": load_rules("demo")["scenarios"]}


@router.post("/scenario", dependencies=[Depends(demo_enabled)])
def set_scenario(req: ScenarioRequest, db: Session = Depends(get_db)) -> dict:
    try:
        return demo.set_scenario(db, req.scenario, req.on, req.plot_id)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.post("/robots/{action}", dependencies=[Depends(demo_enabled)])
def robots(action: str, db: Session = Depends(get_db)) -> dict:
    if action not in {"start", "stop"}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "action must be start or stop")
    return demo.set_running(db, action == "start")


@router.post("/reset", dependencies=[Depends(demo_enabled)])
def reset(db: Session = Depends(get_db)) -> dict:
    return demo.reset(db)

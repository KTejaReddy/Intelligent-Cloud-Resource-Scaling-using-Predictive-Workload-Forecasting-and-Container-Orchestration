"""Simulation Lab endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.db.models import SimulationRun
from app.services.audit import record as audit_record
from app.services.simulator import RUN_TASKS, SCENARIOS, scenario_list, start_scenario, stop_scenario

router = APIRouter(prefix="/api/simulation", tags=["simulation"])


class RunRequest(BaseModel):
    scenario: str
    params: dict = {}


@router.get("/scenarios")
def scenarios(_: object = Depends(require_permission("simulation.view"))):
    return {"items": scenario_list()}


@router.post("/run", status_code=201)
def run_scenario(body: RunRequest, user=Depends(require_permission("simulation.run")),
                 db: Session = Depends(get_db)):
    if body.scenario not in SCENARIOS:
        raise HTTPException(status_code=404, detail=f"Unknown scenario: {body.scenario}")
    run = start_scenario(db, user, body.scenario, body.params)
    audit_record(db, user, "simulation.run", "simulation", run.id,
                 {"scenario": body.scenario, "params": body.params})
    return {"id": run.id, "scenario": body.scenario, "status": "running"}


@router.get("/runs")
def list_runs(limit: int = 30, _: object = Depends(require_permission("simulation.view")),
              db: Session = Depends(get_db)):
    rows = db.query(SimulationRun).order_by(SimulationRun.started_at.desc()).limit(limit).all()
    return {"items": [
        {"id": r.id, "scenario": r.scenario, "label": r.label, "status": r.status,
         "progress": r.progress, "results": r.results, "params": r.params,
         "created_by": r.created_by,
         "started_at": r.started_at.isoformat() if r.started_at else None,
         "finished_at": r.finished_at.isoformat() if r.finished_at else None}
        for r in rows
    ]}


@router.post("/runs/{run_id}/stop")
def stop_run(run_id: int, user=Depends(require_permission("simulation.run")),
             db: Session = Depends(get_db)):
    stop_scenario(db, run_id)
    audit_record(db, user, "simulation.stop", "simulation", run_id)
    return {"ok": True}

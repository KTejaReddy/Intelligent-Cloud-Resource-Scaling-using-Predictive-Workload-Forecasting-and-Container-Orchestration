"""AI Model management & training endpoints."""
from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.ml.engine import evaluate_models, generate_workload_series, model_info_list
from app.ml.models import MODEL_BY_NAME, build_model
from app.services.audit import record as audit_record
from app.services.simulator import RUN_TASKS

router = APIRouter(prefix="/api/ai", tags=["ai-models"])

# in-memory training registry
TRAINING: dict[str, dict] = {}
TRAINED: dict[str, dict] = {}


class TrainRequest(BaseModel):
    model: str
    target: str = "cpu"
    epochs: int | None = None


@router.get("/models")
def list_models(_: object = Depends(require_permission("ai.models.view"))):
    out = []
    for info in model_info_list():
        name = info["name"]
        trained = TRAINED.get(name) or {}
        out.append({
            **info,
            "status": "training" if name in TRAINING else ("trained" if trained else "ready"),
            "trained_at": trained.get("at"),
            "metrics": trained.get("metrics"),
            "loss": trained.get("loss", [])[-30:],
            "importances": trained.get("importances"),
        })
    return {"items": out}


@router.post("/train")
def train_model(body: TrainRequest, user=Depends(require_permission("ai.models.train")),
                db: Session = Depends(get_db)):
    if body.model not in MODEL_BY_NAME:
        raise HTTPException(status_code=404, detail=f"Unknown model: {body.model}")
    if body.model in TRAINING:
        raise HTTPException(status_code=409, detail="Model is already training")

    series = generate_workload_series(f"train:{body.model}:{body.target}", hours=336, kind=body.target, base=50, amp=20)
    TRAINING[body.model] = {"progress": 0, "target": body.target}

    def _train_sync() -> dict:
        model = build_model(body.model, horizon=24)
        if body.model in ("lstm", "xgboost"):
            if hasattr(model, "epochs") and body.epochs:
                model.epochs = min(int(body.epochs), 300)
        t0 = time.time()
        model.fit(series)
        evals = evaluate_models(series, test_points=48, models=[body.model])
        metrics = evals[0]["metrics"] if evals else None
        importances = getattr(model, "importance", None)
        return {
            "model": body.model, "display": model.display, "color": model.color,
            "duration_s": round(time.time() - t0, 2),
            "metrics": metrics, "loss": model.loss_curve()[-60:],
            "importances": importances,
            "target": body.target,
            "at": time.time(),
        }

    async def _train_async() -> None:
        try:
            for i in range(1, 6):
                await asyncio.sleep(0.4)
                TRAINING[body.model]["progress"] = i * 20
            result = await asyncio.to_thread(_train_sync)
            TRAINED[body.model] = result
            TRAINING.pop(body.model, None)
            from app.core.events import publish

            await publish("ai", {"event": "training_complete", "model": body.model, "metrics": result["metrics"]})
        except Exception as exc:  # pragma: no cover
            TRAINING.pop(body.model, None)
            from app.core.events import publish

            await publish("ai", {"event": "training_failed", "model": body.model, "error": str(exc)})

    from app.core.events import get_background_loop

    RUN_TASKS[f"train:{body.model}"] = get_background_loop().create_task(_train_async())
    audit_record(db, user, "ai.train", "ai_models", body.model, {"target": body.target})
    return {"ok": True, "model": body.model, "status": "training"}


@router.get("/training-status")
def training_status(_: object = Depends(require_permission("ai.models.view"))):
    return {
        "training": [{"model": k, "progress": v["progress"], "target": v["target"]}
                     for k, v in TRAINING.items()],
        "trained": TRAINED,
    }


@router.post("/deploy/{model}")
def deploy_model(model: str, user=Depends(require_permission("ai.models.deploy")),
                 db: Session = Depends(get_db)):
    if model not in TRAINED:
        raise HTTPException(status_code=400, detail="Model must be trained before deployment")
    TRAINED[model]["deployed"] = True
    TRAINED[model]["deployed_at"] = time.time()
    audit_record(db, user, "ai.deploy", "ai_models", model)
    return {"ok": True, "model": model, "deployed": True}


@router.get("/compare")
def compare(target: str = "cpu", _: object = Depends(require_permission("ai.models.view"))):
    series = generate_workload_series(f"compare:{target}", hours=336, kind=target, base=50, amp=20)
    evals = evaluate_models(series, test_points=48)
    return {"items": evals, "unit": "%"}

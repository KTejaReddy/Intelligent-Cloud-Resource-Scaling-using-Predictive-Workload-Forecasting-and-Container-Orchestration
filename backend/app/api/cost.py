"""Cost optimization endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.db.models import CostReport
from app.services.audit import record as audit_record
from app.services.cost import overview, recommendations, trend

router = APIRouter(prefix="/api/cost", tags=["cost"])


@router.get("/overview")
def cost_overview(_: object = Depends(require_permission("cost.view")), db: Session = Depends(get_db)):
    return overview(db)


@router.get("/reports")
def reports(_: object = Depends(require_permission("cost.view")), db: Session = Depends(get_db)):
    rows = db.query(CostReport).order_by(CostReport.month.desc()).limit(12).all()
    return {"items": [
        {"month": r.month, "total": r.total, "compute": r.compute, "storage": r.storage,
         "network": r.network, "services": r.services, "idle_cost": r.idle_cost,
         "savings": r.savings, "breakdown": r.breakdown, "created_at": r.created_at.isoformat()}
        for r in rows
    ]}


@router.get("/recommendations")
def cost_recommendations(_: object = Depends(require_permission("cost.view")),
                         db: Session = Depends(get_db)):
    return {"items": recommendations(db)}


@router.get("/trend")
def cost_trend(_: object = Depends(require_permission("cost.view")), db: Session = Depends(get_db)):
    return {"items": trend(db)}


@router.post("/reports/generate")
def generate_report(user=Depends(require_permission("cost.manage")), db: Session = Depends(get_db)):
    data = overview(db)
    report = CostReport(
        month="2026-08", total=data["current_month"]["total"],
        compute=data["current_month"]["compute"], storage=data["current_month"]["storage"],
        network=data["current_month"]["network"], services=data["current_month"]["services"],
        idle_cost=data["idle_cost"],
        savings={"rightsizing": round(data["savings_potential"] * 0.4, 2),
                 "spot": round(data["savings_potential"] * 0.3, 2),
                 "reserved": round(data["savings_potential"] * 0.3, 2),
                 "total": round(data["savings_potential"], 2)},
        breakdown=data["breakdown"]["by_provider"],
    )
    db.add(report)
    db.commit()
    audit_record(db, user, "cost.report.generate", "cost", report.id, {"month": report.month})
    return {"ok": True, "report_id": report.id}

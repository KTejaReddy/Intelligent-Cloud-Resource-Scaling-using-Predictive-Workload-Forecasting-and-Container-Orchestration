"""Platform settings endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.db.models import Setting, User
from app.services.audit import record as audit_record

router = APIRouter(prefix="/api/settings", tags=["settings"])

DEFAULTS = {
    "platform_name": "CloudPilot",
    "cost_currency": "USD",
    "forecast_refresh_minutes": 15,
    "notification_level": "high",
    "log_retention_days": 30,
    "spot_enabled": True,
    "reserved_percent": 40,
    "alert_webhook": "",
    "theme": "dark",
    "scaling_grace_period": 120,
}


@router.get("")
def get_settings(user=Depends(require_permission("settings.view")), db: Session = Depends(get_db)):
    rows = {s.key: s.value for s in db.query(Setting).all()}
    settings = {**DEFAULTS, **rows}
    return {
        "settings": settings,
        "profile": {"full_name": user.full_name, "email": user.email, "username": user.username,
                    "role": user.role, "avatar_color": user.avatar_color,
                    "preferences": user.preferences or {}},
    }


@router.patch("")
def update_settings(body: dict, user=Depends(require_permission("settings.manage")),
                    db: Session = Depends(get_db)):
    profile = body.pop("profile", None)
    for key, value in body.items():
        setting = db.query(Setting).get(key)
        if setting:
            setting.value = value
        else:
            db.add(Setting(key=key, value=value))
    if profile:
        for f in ("full_name", "email", "avatar_color"):
            if f in profile and profile[f]:
                setattr(user, f, profile[f])
        if "preferences" in profile and isinstance(profile["preferences"], dict):
            user.preferences = {**(user.preferences or {}), **profile["preferences"]}
    db.commit()
    audit_record(db, user, "settings.update", "settings", None, {"changed": list(body.keys())})
    return {"ok": True}

"""Authentication, user & API-key management."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission
from app.core.database import get_db
from app.core.permissions import ROLES, merge_permissions, permissions_for_role
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import ApiKey, User
from app.services.audit import record as audit_record

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str = Field(min_length=8)


class UserCreate(BaseModel):
    username: str = Field(min_length=3)
    email: EmailStr
    full_name: str
    password: str = Field(min_length=8)
    role: str = "developer"


class UserUpdate(BaseModel):
    role: str | None = None
    full_name: str | None = None
    email: EmailStr | None = None
    is_active: bool | None = None


class ApiKeyCreate(BaseModel):
    name: str
    scopes: list[str] = []


def _user_payload(user: User) -> dict:
    return {
        "id": user.id, "username": user.username, "email": user.email,
        "full_name": user.full_name, "role": user.role,
        "avatar_color": user.avatar_color, "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login": user.last_login.isoformat() if user.last_login else None,
        **merge_permissions(user.role),
    }


@router.post("/login")
def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == body.username).first()
    if not user or not verify_password(body.password, user.hashed_password):
        audit_record(db, None, "user.login_failed", "auth", body.username,
                     {"ip": request.client.host if request.client else None}, severity="warn")
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account disabled")
    user.last_login = datetime.now(timezone.utc)
    db.commit()
    audit_record(db, user, "user.login", "auth", user.id, {"ip": request.client.host if request.client else None})
    token = create_access_token(user.username, user.role)
    return {"access_token": token, "token_type": "bearer", "user": _user_payload(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _user_payload(user)


@router.post("/change-password")
def change_password(body: ChangePasswordRequest, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.old_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Old password is incorrect")
    user.hashed_password = hash_password(body.new_password)
    db.commit()
    audit_record(db, user, "user.change_password", "auth", user.id)
    return {"ok": True}


# ------------------------------------------------------------------ users (admin)
@router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_permission("users.view"))):
    users = db.query(User).all()
    return [_user_payload(u) for u in users]


@router.post("/users", status_code=201)
def create_user(body: UserCreate, request: Request, db: Session = Depends(get_db),
                admin: User = Depends(require_permission("users.manage"))):
    if body.role not in ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Choose from {list(ROLES)}")
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(status_code=409, detail="Username already exists")
    user = User(username=body.username, email=body.email, full_name=body.full_name,
                role=body.role, hashed_password=hash_password(body.password))
    db.add(user)
    db.commit()
    audit_record(db, admin, "user.create", "auth", user.id,
                 {"ip": request.client.host if request.client else None})
    return _user_payload(user)


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db),
                admin: User = Depends(require_permission("users.manage"))):
    user = db.query(User).get(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if body.role is not None:
        if body.role not in ROLES:
            raise HTTPException(status_code=400, detail="Invalid role")
        user.role = body.role
    if body.full_name is not None:
        user.full_name = body.full_name
    if body.email is not None:
        user.email = body.email
    if body.is_active is not None:
        user.is_active = body.is_active
    db.commit()
    audit_record(db, admin, "user.update", "auth", user.id, {"changes": body.model_dump(exclude_none=True)})
    return _user_payload(user)


# ------------------------------------------------------------------- api keys
@router.get("/api-keys")
def list_api_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    keys = db.query(ApiKey).filter(ApiKey.user_id == user.id).all()
    return [
        {"id": k.id, "name": k.name, "prefix": k.prefix, "scopes": k.scopes,
         "revoked": k.revoked, "last_used": k.last_used.isoformat() if k.last_used else None,
         "created_at": k.created_at.isoformat() if k.created_at else None}
        for k in keys
    ]


@router.post("/api-keys", status_code=201)
def create_api_key(body: ApiKeyCreate, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    raw = "ckp_" + secrets.token_urlsafe(24)
    key = ApiKey(user_id=user.id, name=body.name,
                 key_hash=hashlib.sha256(raw.encode()).hexdigest(),
                 prefix="ckp_", scopes=body.scopes or permissions_for_role(user.role))
    db.add(key)
    db.commit()
    audit_record(db, user, "api_key.create", "auth", key.id, {"name": body.name})
    return {"id": key.id, "name": key.name, "key": raw, "scopes": key.scopes}


@router.delete("/api-keys/{key_id}")
def revoke_api_key(key_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    key = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.user_id == user.id).first()
    if not key:
        raise HTTPException(status_code=404, detail="Key not found")
    key.revoked = True
    db.commit()
    audit_record(db, user, "api_key.revoke", "auth", key_id)
    return {"ok": True}


@router.get("/roles")
def roles():
    return [{"key": k, "label": v, "permissions": permissions_for_role(k)} for k, v in ROLES.items()]

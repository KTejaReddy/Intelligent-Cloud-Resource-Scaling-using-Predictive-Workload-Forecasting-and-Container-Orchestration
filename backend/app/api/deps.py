"""Shared FastAPI dependencies: authentication, RBAC, rate limiting."""
from __future__ import annotations

import hashlib
from typing import Any, Callable

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import role_has_permission
from app.core.security import decode_access_token, rate_limit_ok
from app.db.models import ApiKey, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated user from a JWT or an API key."""
    auth_header = request.headers.get("Authorization", "")
    api_key = request.headers.get("X-API-Key")
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
    elif credentials:
        token = credentials.credentials

    if token:
        try:
            payload = decode_access_token(token)
            user = db.query(User).filter(User.username == payload.get("sub")).first()
            if user and user.is_active:
                return user
        except Exception:
            pass
    if api_key:
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        key = db.query(ApiKey).filter(ApiKey.key_hash == key_hash, ApiKey.revoked == False).first()  # noqa: E712
        if key:
            user = db.query(User).get(key.user_id)
            if user and user.is_active:
                return user
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")


def require_permission(permission: str) -> Callable:
    """Dependency factory enforcing RBAC on an endpoint."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if not role_has_permission(user.role, permission):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Permission denied: requires '{permission}'")
        return user

    return checker


def rate_limited(request: Request) -> None:
    client = request.client.host if request.client else "unknown"
    if not rate_limit_ok(client):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again shortly.")


def paginate(query: Any, page: int = 1, page_size: int = 20, order_by: Any = None) -> tuple[list, dict]:
    """Apply pagination metadata to a SQLAlchemy query."""
    page = max(1, page)
    page_size = min(max(1, page_size), 200)
    total = query.count()
    if order_by is not None:
        query = query.order_by(order_by)
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    pages = max(1, (total + page_size - 1) // page_size)
    return list(items), {"page": page, "page_size": page_size, "total": total, "pages": pages}


def model_to_dict(instance: Any, exclude: set[str] | None = None) -> dict[str, Any]:
    exclude = exclude or set()
    out: dict[str, Any] = {}
    for col in instance.__table__.columns:
        if col.name in exclude:
            continue
        value = getattr(instance, col.name)
        if hasattr(value, "isoformat"):
            value = value.isoformat()
        out[col.name] = value
    return out

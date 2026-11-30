"""Shared authentication, serialization and audit helpers.

Portal routers import these helpers instead of duplicating common logic.
"""
import json
from datetime import date, datetime
from typing import Any

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from ..database import get_db
from .. import models
from ..security import decode_access_token

bearer = HTTPBearer(auto_error=False)

def serialize(obj: Any) -> dict:
    data = {}
    for column in obj.__table__.columns:
        if column.name == "password_hash":
            continue
        value = getattr(obj, column.name)
        if isinstance(value, (datetime, date)):
            value = value.isoformat()
        data[column.name] = value
    if isinstance(obj, models.User):
        role = getattr(obj, "_role_name", None)
        data["role_name"] = role
    if isinstance(obj, models.AuditLog):
        try:
            data["details"] = json.loads(data["details"]) if data.get("details") else {}
        except (ValueError, TypeError):
            pass
    return data


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                     db: Session = Depends(get_db)):
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", ""))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = db.get(models.User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive or unavailable")
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key not in {"SUPERADMIN", "FINANCE_ADMIN", "HR_ADMIN", "ADMIN", "FACULTY", "HOD", "PRINCIPAL", "STUDENT"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authorised portal access required")
    return user


def require_superadmin(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key != "SUPERADMIN":
        raise HTTPException(status_code=403, detail="Super Admin access required")
    return user


def write_audit(db: Session, actor: models.User, action: str, entity: str,
                entity_id: int | None, details: dict | None = None, institution_id: int | None = None):
    db.add(models.AuditLog(
        actor_id=actor.id, actor_name=actor.full_name, action=action,
        entity=entity, entity_id=str(entity_id) if entity_id is not None else None,
        details=json.dumps(details or {}, default=str), institution_id=institution_id,
    ))


def parse_value(model, key: str, value: Any):
    if value is None:
        return None
    column = model.__table__.columns.get(key)
    if column is None:
        return value
    python_type = column.type.python_type
    if value == "" and column.nullable:
        return None
    if python_type is date and isinstance(value, str):
        return date.fromisoformat(value)
    if python_type is datetime and isinstance(value, str):
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    if python_type is bool:
        if isinstance(value, str):
            return value.lower() in ("true", "1", "yes", "on")
        return bool(value)
    if python_type is int and value != "":
        return int(value)
    if python_type is float and value != "":
        return float(value)
    return value

def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                     db: Session = Depends(get_db)):
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub", ""))
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = db.get(models.User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is inactive or unavailable")
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key not in {"SUPERADMIN", "FINANCE_ADMIN", "HR_ADMIN", "ADMIN", "FACULTY", "HOD", "PRINCIPAL", "STUDENT"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Authorised portal access required")
    return user


def require_superadmin(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key != "SUPERADMIN":
        raise HTTPException(status_code=403, detail="Super Admin access required")
    return user

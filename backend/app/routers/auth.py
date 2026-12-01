"""Shared authentication API used by every portal."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..security import create_access_token, verify_password
from ..core.dependencies import get_current_user, write_audit

router = APIRouter()

@router.post("/api/auth/login")
def login(payload: dict, db: Session = Depends(get_db)):
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))
    user = db.scalar(select(models.User).where(models.User.username == username))
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    role = db.get(models.Role, user.role_id) if user.role_id else None
    institution = db.get(models.Institution, user.institution_id) if user.institution_id else None
    if not role or role.key not in {"SUPERADMIN", "FINANCE_ADMIN", "HR_ADMIN", "ADMIN", "FACULTY", "HOD", "PRINCIPAL", "STUDENT"}:
        raise HTTPException(status_code=403, detail="This account does not have access to an available portal")
    user.last_login = datetime.utcnow()
    write_audit(db, user, "LOGIN", "USER", user.id, {"username": user.username})
    db.commit()
    return {"access_token": create_access_token(user.id, user.username, role.key), "token_type": "bearer",
            "user": {"id": user.id, "username": user.username, "full_name": user.full_name,
                     "email": user.email, "role": role.key,
                     "institution_id": user.institution_id,
                     "institution_name": institution.name if institution else None,
                     "institution_code": institution.code if institution else None}}


@router.get("/api/auth/me")
def me(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    institution = db.get(models.Institution, user.institution_id) if user.institution_id else None
    return {"id": user.id, "username": user.username, "full_name": user.full_name,
            "email": user.email, "role": role.key if role else None,
            "institution_id": user.institution_id,
            "institution_name": institution.name if institution else None,
            "institution_code": institution.code if institution else None}



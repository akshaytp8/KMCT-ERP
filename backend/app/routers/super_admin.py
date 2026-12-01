"""Super Admin APIs: institutions, academic masters, users, roles, permissions and reporting."""
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..security import hash_password
from ..core.dependencies import require_superadmin, serialize, write_audit, parse_value

router = APIRouter()

RESOURCES = {
    "institutions": (models.Institution, ["code", "name", "address", "is_active"]),
    "academic-years": (models.AcademicYear, ["institution_id", "label", "start_date", "end_date", "is_current", "is_active"]),
    "courses": (models.Course, ["institution_id", "code", "name", "programme_type", "duration_years", "is_active"]),
    "departments": (models.Department, ["institution_id", "code", "name", "is_active"]),
    "batches": (models.Batch, ["institution_id", "course_id", "label", "start_year", "end_year", "is_active"]),
    "semesters": (models.Semester, ["course_id", "label", "sequence", "is_active"]),
    "users": (models.User, ["username", "full_name", "email", "password", "institution_id", "role_id", "is_active"]),
    "roles": (models.Role, ["key", "name", "description", "is_system"]),
    "permissions": (models.Permission, ["key", "name", "module", "description"]),
    "role-permissions": (models.RolePermission, ["role_id", "permission_id", "is_granted"]),
    "portal-access": (models.PortalAccess, ["user_id", "portal_key", "can_view", "can_create", "can_update", "can_delete"]),
    "approval-workflows": (models.ApprovalWorkflow, ["institution_id", "name", "module", "level1_role", "level2_role", "is_active"]),
    "notification-configs": (models.NotificationConfig, ["institution_id", "event_key", "channel_email", "channel_in_app", "enabled"]),
}
READ_ONLY = {
    "students": models.Student,
    "employees": models.Employee,
}

@router.get("/api/admin/dashboard")
def dashboard(user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    students = db.scalar(select(func.count(models.Student.id))) or 0
    employees = db.scalar(select(func.count(models.Employee.id))) or 0
    billed = db.scalar(select(func.coalesce(func.sum(models.FeeAssignment.amount), 0))) or 0
    collected = db.scalar(select(func.coalesce(func.sum(models.Payment.amount), 0)).where(models.Payment.status == "Success")) or 0
    outstanding = max(float(billed) - float(collected), 0)
    today = date.today()
    present = db.scalar(select(func.count(models.AttendanceRecord.id)).where(
        models.AttendanceRecord.attendance_date == today,
        func.lower(models.AttendanceRecord.status) == "present")) or 0
    pending_leaves = db.scalar(select(func.count(models.LeaveApplication.id)).where(
        func.lower(models.LeaveApplication.status) == "pending")) or 0
    audit_count = db.scalar(select(func.count(models.AuditLog.id))) or 0
    monthly = []
    year, month = today.year, today.month
    for offset in range(5, -1, -1):
        month_index = year * 12 + month - 1 - offset
        y, m = divmod(month_index, 12)
        m += 1
        start = date(y, m, 1)
        if m == 12:
            end = date(y + 1, 1, 1)
        else:
            end = date(y, m + 1, 1)
        amount = db.scalar(select(func.coalesce(func.sum(models.Payment.amount), 0)).where(
            models.Payment.status == "Success",
            models.Payment.paid_at >= datetime.combine(start, datetime.min.time()),
            models.Payment.paid_at < datetime.combine(end, datetime.min.time()))) or 0
        monthly.append({"month": start.strftime("%Y-%m"), "label": start.strftime("%b %Y"), "amount": float(amount)})
    recent_audit = db.scalars(select(models.AuditLog).order_by(models.AuditLog.created_at.desc()).limit(8)).all()
    return {"students": students, "employees": employees, "billed": float(billed),
            "collected": float(collected), "outstanding": outstanding,
            "present_today": present, "pending_leaves": pending_leaves,
            "audit_entries": audit_count, "monthly_collection": monthly,
            "recent_audit": [serialize(x) for x in recent_audit]}


@router.get("/api/admin/audit-logs")
def audit_logs(limit: int = 100, entity: str | None = None,
               user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    stmt = select(models.AuditLog).order_by(models.AuditLog.created_at.desc()).limit(min(max(limit, 1), 500))
    if entity:
        stmt = stmt.where(models.AuditLog.entity == entity.upper())
    return [serialize(x) for x in db.scalars(stmt).all()]


@router.get("/api/admin/institution-reports")
def institution_reports(user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    institutions = db.scalars(select(models.Institution).order_by(models.Institution.name)).all()
    output = []
    for institution in institutions:
        students = db.scalar(select(func.count(models.Student.id)).where(models.Student.institution_id == institution.id)) or 0
        employees = db.scalar(select(func.count(models.Employee.id)).where(models.Employee.institution_id == institution.id)) or 0
        billed = db.scalar(select(func.coalesce(func.sum(models.FeeAssignment.amount), 0)).where(models.FeeAssignment.institution_id == institution.id)) or 0
        collected = db.scalar(select(func.coalesce(func.sum(models.Payment.amount), 0)).where(
            models.Payment.institution_id == institution.id, models.Payment.status == "Success")) or 0
        output.append({"institution_id": institution.id, "institution": institution.name,
                       "code": institution.code, "students": students, "employees": employees,
                       "billed": float(billed), "collected": float(collected),
                       "outstanding": max(float(billed) - float(collected), 0)})
    return output


@router.get("/api/admin/{resource}")
def list_resource(resource: str, user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    if resource in READ_ONLY:
        model = READ_ONLY[resource]
        output = []
        for record in db.scalars(select(model).order_by(model.id.desc()).limit(500)).all():
            item = serialize(record)
            institution = db.get(models.Institution, record.institution_id) if getattr(record, "institution_id", None) else None
            item["institution_name"] = institution.name if institution else "Unassigned institution"
            item["institution_code"] = institution.code if institution else None
            output.append(item)
        return output
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown resource")
    model, _ = RESOURCES[resource]
    records = db.scalars(select(model).order_by(model.id.desc()).limit(500)).all()
    output = []
    for record in records:
        item = serialize(record)
        if getattr(record, "institution_id", None):
            institution = db.get(models.Institution, record.institution_id)
            item["institution_name"] = institution.name if institution else None
            item["institution_code"] = institution.code if institution else None
        if getattr(record, "course_id", None):
            course = db.get(models.Course, record.course_id)
            item["course_name"] = course.name if course else None
            if course and not getattr(record, "institution_id", None):
                institution = db.get(models.Institution, course.institution_id) if course.institution_id else None
                item["institution_name"] = institution.name if institution else "Unassigned institution"
                item["institution_code"] = institution.code if institution else None
        if isinstance(record, models.User):
            role = db.get(models.Role, record.role_id) if record.role_id else None
            item["role_name"] = role.name if role else "Unassigned"
        if isinstance(record, models.PortalAccess):
            target = db.get(models.User, record.user_id)
            item["username"] = target.username if target else "Unknown"
        if isinstance(record, models.RolePermission):
            role = db.get(models.Role, record.role_id)
            permission = db.get(models.Permission, record.permission_id)
            item["role_name"] = role.name if role else "Unknown"
            item["permission_name"] = permission.name if permission else "Unknown"
        output.append(item)
    return output


@router.post("/api/admin/{resource}")
def create_resource(resource: str, payload: dict, user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown or read-only resource")
    model, allowed = RESOURCES[resource]
    data = {k: parse_value(model, k, v) for k, v in payload.items()
            if k in allowed and k != "password"
            and (v != "" or model.__table__.columns.get(k).nullable)}
    if resource in {"academic-years", "courses", "departments", "batches"}:
        institution_id = data.get("institution_id")
        if not institution_id or not db.get(models.Institution, institution_id):
            raise HTTPException(status_code=422, detail="Select a valid institution")
    if resource == "batches":
        course = db.get(models.Course, data.get("course_id")) if data.get("course_id") else None
        if not course or course.institution_id != data.get("institution_id"):
            raise HTTPException(status_code=422, detail="Select a course belonging to the chosen institution")
    if resource == "semesters":
        course = db.get(models.Course, data.get("course_id")) if data.get("course_id") else None
        if not course:
            raise HTTPException(status_code=422, detail="Select a valid course")
    if resource == "users":
        password = payload.get("password")
        if not password:
            raise HTTPException(status_code=422, detail="A temporary password is required when creating a user")
        data["password_hash"] = hash_password(str(password))
    try:
        record = model(**data)
        db.add(record)
        db.flush()
        institution_id = getattr(record, "institution_id", None)
        audit_data = {k: v for k, v in data.items() if k != "password_hash"}
        write_audit(db, user, "CREATE", resource.upper(), record.id, audit_data, institution_id)
        db.commit()
        db.refresh(record)
        result = serialize(record)
        if isinstance(record, models.User):
            role = db.get(models.Role, record.role_id) if record.role_id else None
            result["role_name"] = role.name if role else "Unassigned"
        return result
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A unique value or related record conflicts with existing data") from exc
    except (ValueError, TypeError) as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=f"Invalid field value: {exc}") from exc


@router.patch("/api/admin/{resource}/{record_id}")
def update_resource(resource: str, record_id: int, payload: dict,
                    user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown or read-only resource")
    model, allowed = RESOURCES[resource]
    record = db.get(model, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    data = {k: parse_value(model, k, v) for k, v in payload.items()
            if k in allowed and k != "password"
            and (v != "" or model.__table__.columns.get(k).nullable)}
    if resource == "users" and payload.get("password"):
        record.password_hash = hash_password(str(payload["password"]))
    try:
        if resource in {"academic-years", "courses", "departments", "batches"}:
            institution_id = data.get("institution_id", getattr(record, "institution_id", None))
            if not institution_id or not db.get(models.Institution, institution_id):
                raise HTTPException(status_code=422, detail="Select a valid institution")
        if resource == "batches":
            course_id = data.get("course_id", record.course_id)
            institution_id = data.get("institution_id", record.institution_id)
            course = db.get(models.Course, course_id) if course_id else None
            if not course or course.institution_id != institution_id:
                raise HTTPException(status_code=422, detail="Select a course belonging to the chosen institution")
        if resource == "semesters":
            course_id = data.get("course_id", record.course_id)
            if not course_id or not db.get(models.Course, course_id):
                raise HTTPException(status_code=422, detail="Select a valid course")
        for key, value in data.items():
            setattr(record, key, value)
        db.flush()
        write_audit(db, user, "UPDATE", resource.upper(), record.id, data,
                    getattr(record, "institution_id", None))
        db.commit()
        db.refresh(record)
        result = serialize(record)
        if isinstance(record, models.User):
            role = db.get(models.Role, record.role_id) if record.role_id else None
            result["role_name"] = role.name if role else "Unassigned"
        return result
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A unique value or related record conflicts with existing data") from exc
    except (ValueError, TypeError) as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=f"Invalid field value: {exc}") from exc


@router.delete("/api/admin/{resource}/{record_id}")
def delete_resource(resource: str, record_id: int,
                    user: models.User = Depends(require_superadmin), db: Session = Depends(get_db)):
    if resource not in RESOURCES:
        raise HTTPException(status_code=404, detail="Unknown or read-only resource")
    model, _ = RESOURCES[resource]
    record = db.get(model, record_id)
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    if isinstance(record, models.Role) and record.is_system:
        raise HTTPException(status_code=403, detail="System roles cannot be deleted")
    if isinstance(record, models.User) and record.id == user.id:
        raise HTTPException(status_code=403, detail="You cannot delete your own account")
    snapshot = serialize(record)
    db.delete(record)
    write_audit(db, user, "DELETE", resource.upper(), record_id, snapshot,
                snapshot.get("institution_id"))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This record is still referenced by other records") from exc
    return {"deleted": True, "id": record_id}

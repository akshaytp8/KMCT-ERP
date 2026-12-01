"""Institution Admin APIs: admissions, student records, academic mapping and operations."""
from __future__ import annotations

import csv
import io
import os
import uuid
from pathlib import Path
from datetime import date, datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..security import hash_password
from ..core.dependencies import get_current_user, serialize, write_audit, parse_value

router = APIRouter(prefix="/api/admin-portal", tags=["Institution Admin"])

DEFAULT_UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads" / "student-documents"
UPLOAD_ROOT = Path(os.getenv("STUDENT_DOCUMENT_DIR", str(DEFAULT_UPLOAD_ROOT))).resolve()
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
ALLOWED_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
}

def require_admin(user: models.User, db: Session):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key not in {"ADMIN", "SUPERADMIN"}:
        raise HTTPException(403, "Institution Admin access required")
    return role.key

def institution_filter(stmt, model, user):
    if user.institution_id is not None and hasattr(model, "institution_id"):
        return stmt.where(model.institution_id == user.institution_id)
    return stmt

def get_student(student_id: int, user: models.User, db: Session):
    student = db.get(models.Student, student_id)
    if not student or (user.institution_id and student.institution_id != user.institution_id):
        raise HTTPException(404, "Student not found")
    return student

def admin_audit(db, user, action, entity, entity_id, details=None, institution_id=None):
    write_audit(db, user, action, entity, entity_id, details or {}, institution_id or user.institution_id)

@router.get("/dashboard")
def dashboard(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    student_scope = models.Student.institution_id == user.institution_id if user.institution_id else models.Student.id > 0
    course_scope = models.Course.institution_id == user.institution_id if user.institution_id else models.Course.id > 0
    batch_scope = models.Batch.institution_id == user.institution_id if user.institution_id else models.Batch.id > 0
    class_scope = models.FacultyClass.institution_id == user.institution_id if user.institution_id else models.FacultyClass.id > 0
    today = date.today()
    attendance_scope = models.StudentClassAttendance.institution_id == user.institution_id if user.institution_id else models.StudentClassAttendance.id > 0
    return {
        "students": db.scalar(select(func.count(models.Student.id)).where(student_scope)) or 0,
        "active_students": db.scalar(select(func.count(models.Student.id)).where(student_scope, models.Student.status == "Active")) or 0,
        "courses": db.scalar(select(func.count(models.Course.id)).where(course_scope, models.Course.is_active.is_(True))) or 0,
        "batches": db.scalar(select(func.count(models.Batch.id)).where(batch_scope, models.Batch.is_active.is_(True))) or 0,
        "classes": db.scalar(select(func.count(models.FacultyClass.id)).where(class_scope, models.FacultyClass.is_active.is_(True))) or 0,
        "attendance_today": db.scalar(select(func.count(models.StudentClassAttendance.id)).where(attendance_scope, models.StudentClassAttendance.attendance_date == today)) or 0,
    }

@router.get("/masters")
def masters(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    def rows(model, order):
        stmt = select(model)
        stmt = institution_filter(stmt, model, user)
        return [serialize(x) for x in db.scalars(stmt.order_by(order)).all()]
    return {
        "institutions": rows(models.Institution, models.Institution.name),
        "academic_years": rows(models.AcademicYear, models.AcademicYear.label),
        "courses": rows(models.Course, models.Course.name),
        "departments": rows(models.Department, models.Department.name),
        "batches": rows(models.Batch, models.Batch.label),
        "semesters": [serialize(x) for x in db.scalars(
            select(models.Semester).join(models.Course, models.Semester.course_id == models.Course.id)
            .where(models.Course.institution_id == user.institution_id if user.institution_id else models.Semester.id > 0)
            .order_by(models.Semester.sequence)).all()],
    }

@router.get("/students")
def list_students(search: str | None = None, status: str | None = None,
                  course: str | None = None, batch: str | None = None,
                  user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt = institution_filter(select(models.Student), models.Student, user)
    if search:
        like = f"%{search.strip()}%"
        stmt = stmt.where((models.Student.student_no.ilike(like)) | (models.Student.full_name.ilike(like)))
    if status: stmt = stmt.where(models.Student.status == status)
    if course: stmt = stmt.where(models.Student.course == course)
    if batch: stmt = stmt.where(models.Student.batch == batch)
    rows = db.scalars(stmt.order_by(models.Student.student_no).limit(1000)).all()
    output = []
    for student in rows:
        profile = db.scalar(select(models.AdminStudentProfile).where(models.AdminStudentProfile.student_id == student.id))
        item = serialize(student)
        institution = db.get(models.Institution, student.institution_id) if student.institution_id else None
        item["institution_name"] = institution.name if institution else "Unassigned institution"
        item["institution_code"] = institution.code if institution else None
        item["profile"] = serialize(profile) if profile else None
        output.append(item)
    return output

@router.post("/students")
def create_student(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    student_no = str(payload.get("student_no") or "").strip()
    full_name = str(payload.get("full_name") or "").strip()
    if not student_no or not full_name:
        raise HTTPException(422, "Student number and full name are required")
    target_institution_id = user.institution_id or payload.get("institution_id")
    if not target_institution_id:
        raise HTTPException(422, "Select an institution before creating a student")
    if user.institution_id and payload.get("institution_id") not in (None, "", user.institution_id, str(user.institution_id)):
        raise HTTPException(403, "You cannot create a student under another institution")
    target_institution_id = int(target_institution_id)
    if not db.get(models.Institution, target_institution_id):
        raise HTTPException(404, "Institution not found")
    duplicate = db.scalar(select(models.Student).where(
        models.Student.student_no == student_no,
        models.Student.institution_id == target_institution_id))
    if duplicate:
        raise HTTPException(409, "A student with this student number already exists in the institution")

    course_name = str(payload.get("course") or "").strip()
    batch_label = str(payload.get("batch") or "").strip()
    course_record = None
    batch_record = None
    if course_name:
        course_record = db.scalar(select(models.Course).where(
            models.Course.institution_id == target_institution_id,
            models.Course.name == course_name,
            models.Course.is_active.is_(True)))
        if not course_record:
            raise HTTPException(422, "Select a course configured for the chosen institution")
    if batch_label:
        batch_record = db.scalar(select(models.Batch).where(
            models.Batch.institution_id == target_institution_id,
            models.Batch.label == batch_label,
            models.Batch.is_active.is_(True)))
        if not batch_record:
            raise HTTPException(422, "Select a batch configured for the chosen institution")
        if batch_record.course_id:
            if course_record and batch_record.course_id != course_record.id:
                raise HTTPException(422, "The selected batch does not belong to the selected course")
            if not course_record:
                course_record = db.get(models.Course, batch_record.course_id)
                course_name = course_record.name if course_record else course_name
    student = models.Student(
        institution_id=target_institution_id,
        student_no=student_no, full_name=full_name,
        course=course_name or None, batch=batch_label or None,
        status=payload.get("status") or "Active",
    )
    db.add(student)
    try:
        db.flush()
        profile_fields = {"date_of_birth","gender","email","phone","address","guardian_name","guardian_phone","admission_date"}
        profile_data = {k: parse_value(models.AdminStudentProfile, k, payload[k]) for k in profile_fields if k in payload and payload[k] not in ("", None)}
        if profile_data:
            profile_data.update({"student_id": student.id, "institution_id": student.institution_id})
            db.add(models.AdminStudentProfile(**profile_data))
        admin_audit(db, user, "STUDENT_ADMISSION", "STUDENT", student.id, {"student_no": student_no, "full_name": full_name}, student.institution_id)
        db.commit(); db.refresh(student)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Student number already exists or institution is invalid") from exc
    return serialize(student)

@router.get("/students/{student_id}")
def student_detail(student_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    student = get_student(student_id, user, db)
    profile = db.scalar(select(models.AdminStudentProfile).where(models.AdminStudentProfile.student_id == student.id))
    docs = db.scalars(select(models.AdminStudentDocument).where(models.AdminStudentDocument.student_id == student.id).order_by(models.AdminStudentDocument.uploaded_at.desc())).all()
    history = db.scalars(select(models.StudentAcademicHistory).where(models.StudentAcademicHistory.student_id == student.id).order_by(models.StudentAcademicHistory.effective_date.desc())).all()
    return {"student": serialize(student), "profile": serialize(profile) if profile else None,
            "documents": [serialize(x) for x in docs], "academic_history": [serialize(x) for x in history]}

@router.patch("/students/{student_id}")
def update_student(student_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    student = get_student(student_id, user, db)
    allowed = {"student_no","full_name","course","batch","status"}
    changes = {k: v for k,v in payload.items() if k in allowed}
    if "course" in changes:
        course_name = str(changes.get("course") or "").strip()
        if course_name and not db.scalar(select(models.Course).where(
            models.Course.institution_id == student.institution_id,
            models.Course.name == course_name,
            models.Course.is_active.is_(True))):
            raise HTTPException(422, "Select a course configured for this student's institution")
        changes["course"] = course_name or None
    if "batch" in changes:
        batch_label = str(changes.get("batch") or "").strip()
        batch_record = db.scalar(select(models.Batch).where(
            models.Batch.institution_id == student.institution_id,
            models.Batch.label == batch_label,
            models.Batch.is_active.is_(True))) if batch_label else None
        if batch_label and not batch_record:
            raise HTTPException(422, "Select a batch configured for this student's institution")
        effective_course = changes.get("course", student.course)
        if batch_record and batch_record.course_id:
            batch_course = db.get(models.Course, batch_record.course_id)
            if effective_course and batch_course and batch_course.name != effective_course:
                raise HTTPException(422, "The selected batch does not belong to the selected course")
        changes["batch"] = batch_label or None
    next_number = str(changes.get("student_no", student.student_no)).strip()
    duplicate = db.scalar(select(models.Student).where(
        models.Student.student_no == next_number,
        models.Student.institution_id == student.institution_id,
        models.Student.id != student.id))
    if duplicate:
        raise HTTPException(409, "A student with this student number already exists in the institution")
    if "status" in changes and changes["status"] not in {"Active", "Inactive", "On Hold", "Graduated", "Transferred"}:
        raise HTTPException(422, "Invalid student status")
    for k,v in changes.items(): setattr(student, k, v)
    profile_fields = {"date_of_birth","gender","email","phone","address","guardian_name","guardian_phone","admission_date"}
    profile_data = {k: parse_value(models.AdminStudentProfile, k, payload[k]) for k in profile_fields if k in payload}
    if profile_data:
        profile = db.scalar(select(models.AdminStudentProfile).where(models.AdminStudentProfile.student_id == student.id))
        if not profile:
            profile = models.AdminStudentProfile(student_id=student.id, institution_id=student.institution_id)
            db.add(profile)
        for k,v in profile_data.items(): setattr(profile,k,v)
    admin_audit(db, user, "STUDENT_UPDATE", "STUDENT", student.id, {**changes, **profile_data}, student.institution_id)
    try: db.commit(); db.refresh(student)
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409, "Student number conflicts with another record") from exc
    return serialize(student)

@router.post("/students/bulk-import")
def bulk_import(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    rows = payload.get("rows")
    if not isinstance(rows, list) or not rows:
        raise HTTPException(422, "Provide a non-empty rows array")
    target_institution_id = user.institution_id or payload.get("institution_id")
    if not target_institution_id:
        raise HTTPException(422, "Select an institution before importing students")
    target_institution_id = int(target_institution_id)
    if not db.get(models.Institution, target_institution_id):
        raise HTTPException(404, "Institution not found")
    if user.institution_id and target_institution_id != user.institution_id:
        raise HTTPException(403, "You cannot import students into another institution")
    created, skipped = [], []
    for index, row in enumerate(rows, start=1):
        student_no = str(row.get("student_no") or "").strip()
        full_name = str(row.get("full_name") or "").strip()
        if not student_no or not full_name:
            skipped.append({"row": index, "reason": "Student number and full name are required"}); continue
        exists = db.scalar(select(models.Student).where(
            models.Student.student_no == student_no,
            models.Student.institution_id == target_institution_id))
        if exists:
            skipped.append({"row": index, "student_no": student_no, "reason": "Student number already exists"}); continue
        course_name = str(row.get("course") or "").strip()
        batch_label = str(row.get("batch") or "").strip()
        course_record = None
        batch_record = None
        if course_name:
            course_record = db.scalar(select(models.Course).where(
                models.Course.institution_id == target_institution_id,
                models.Course.name == course_name,
                models.Course.is_active.is_(True)))
            if not course_record:
                skipped.append({"row": index, "student_no": student_no, "reason": "Course is not configured for this institution"}); continue
        if batch_label:
            batch_record = db.scalar(select(models.Batch).where(
                models.Batch.institution_id == target_institution_id,
                models.Batch.label == batch_label,
                models.Batch.is_active.is_(True)))
            if not batch_record:
                skipped.append({"row": index, "student_no": student_no, "reason": "Batch is not configured for this institution"}); continue
            if batch_record.course_id:
                if course_record and batch_record.course_id != course_record.id:
                    skipped.append({"row": index, "student_no": student_no, "reason": "Batch does not belong to the selected course"}); continue
                if not course_record:
                    course_record = db.get(models.Course, batch_record.course_id)
                    course_name = course_record.name if course_record else course_name
        obj = models.Student(institution_id=target_institution_id,
            student_no=student_no, full_name=full_name, course=course_name or None, batch=batch_label or None,
            status=row.get("status") or "Active")
        db.add(obj); db.flush(); created.append(obj.student_no)
    admin_audit(db, user, "STUDENT_BULK_IMPORT", "STUDENT", None, {"created": len(created), "skipped": len(skipped)})
    db.commit()
    return {"created": created, "skipped": skipped, "created_count": len(created), "skipped_count": len(skipped)}

@router.post("/students/{student_id}/promote")
def promote_student(student_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    student = get_student(student_id, user, db)
    course_id = payload.get("course_id")
    batch_id = payload.get("batch_id")
    year_id = payload.get("academic_year_id")
    semester_id = payload.get("semester_id")
    course = db.get(models.Course, int(course_id)) if course_id else None
    batch = db.get(models.Batch, int(batch_id)) if batch_id else None
    year = db.get(models.AcademicYear, int(year_id)) if year_id else None
    semester = db.get(models.Semester, int(semester_id)) if semester_id else None
    for item, label in [(course,"Course"),(batch,"Batch"),(year,"Academic year"),(semester,"Semester")]:
        if item is None and payload.get({"Course":"course_id","Batch":"batch_id","Academic year":"academic_year_id","Semester":"semester_id"}[label]):
            raise HTTPException(404, f"{label} not found")
        if item is not None and user.institution_id and getattr(item,"institution_id",user.institution_id) not in (None,user.institution_id):
            raise HTTPException(403, f"{label} belongs to another institution")
    if batch and course and batch.course_id not in (None, course.id):
        raise HTTPException(422, "Selected batch does not belong to the selected course")
    if semester and semester.course_id:
        semester_course = db.get(models.Course, semester.course_id)
        if not semester_course or (user.institution_id and semester_course.institution_id not in (None, user.institution_id)):
            raise HTTPException(403, "Semester belongs to another institution")
        if course and semester.course_id != course.id:
            raise HTTPException(422, "Selected semester does not belong to the selected course")
    db.query(models.StudentAcademicHistory).filter(
        models.StudentAcademicHistory.student_id == student.id,
        models.StudentAcademicHistory.is_current.is_(True)
    ).update({"is_current": False})
    course_label = course.name if course else student.course
    batch_label = batch.label if batch else student.batch
    semester_label = semester.label if semester else None
    if course_label is not None: student.course = course_label
    if batch_label is not None: student.batch = batch_label
    history = models.StudentAcademicHistory(
        institution_id=student.institution_id, student_id=student.id,
        academic_year_id=year.id if year else None, course_id=course.id if course else None,
        batch_id=batch.id if batch else None, semester_id=semester.id if semester else None,
        course_label=course_label, batch_label=batch_label, semester_label=semester_label,
        effective_date=date.fromisoformat(payload.get("effective_date") or date.today().isoformat()),
        remarks=payload.get("remarks"), is_current=True, updated_by=user.id,
    )
    db.add(history)
    admin_audit(db, user, "STUDENT_PROMOTION", "STUDENT", student.id, {
        "course": course_label, "batch": batch_label, "semester": semester_label,
        "academic_year": year.label if year else None,
    }, student.institution_id)
    db.commit()
    return {"student": serialize(student), "academic_record": serialize(history)}

@router.get("/students/{student_id}/academic-history")
def student_academic_history(student_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db); student = get_student(student_id, user, db)
    rows = db.scalars(select(models.StudentAcademicHistory).where(
        models.StudentAcademicHistory.student_id == student.id).order_by(models.StudentAcademicHistory.effective_date.desc())).all()
    return [serialize(x) for x in rows]

@router.post("/students/{student_id}/portal-account")
def create_student_account(student_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    student = get_student(student_id, user, db)
    username = str(payload.get("username") or "").strip()
    email = str(payload.get("email") or "").strip()
    password = str(payload.get("password") or "")
    if not username or not email or len(password) < 8:
        raise HTTPException(422, "Username, email and a password of at least 8 characters are required")
    if db.scalar(select(models.StudentPortalProfile).where(models.StudentPortalProfile.student_id == student.id)):
        raise HTTPException(409, "This student already has a portal account")
    role = db.scalar(select(models.Role).where(models.Role.key == "STUDENT"))
    if not role: raise HTTPException(409, "Student role is not configured")
    account = models.User(username=username, full_name=student.full_name, email=email,
        password_hash=hash_password(password), institution_id=student.institution_id,
        role_id=role.id, is_active=True)
    db.add(account)
    try:
        db.flush()
        db.add(models.StudentPortalProfile(user_id=account.id, student_id=student.id, institution_id=student.institution_id))
        admin_audit(db,user,"STUDENT_PORTAL_ACCOUNT_CREATE","USER",account.id,{"student_id":student.id,"username":username},student.institution_id)
        db.commit(); db.refresh(account)
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409,"Username or email already exists") from exc
    return {"id": account.id, "username": account.username, "full_name": account.full_name, "email": account.email, "role": "STUDENT"}

@router.get("/user-access")
def user_access(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt = select(models.User)
    if user.institution_id: stmt = stmt.where(models.User.institution_id == user.institution_id)
    rows = db.scalars(stmt.order_by(models.User.full_name)).all()
    result=[]
    for account in rows:
        role=db.get(models.Role,account.role_id) if account.role_id else None
        result.append({"id":account.id,"username":account.username,"full_name":account.full_name,
            "email":account.email,"role":role.key if role else "UNASSIGNED","is_active":account.is_active})
    return result

@router.post("/students/{student_id}/documents")
async def upload_student_document(student_id: int, document_type: str,
                                  file: UploadFile = File(...),
                                  user: models.User = Depends(get_current_user),
                                  db: Session = Depends(get_db)):
    require_admin(user, db)
    student = get_student(student_id, user, db)
    content_type = file.content_type or "application/octet-stream"
    if content_type not in ALLOWED_TYPES:
        raise HTTPException(415, "Only PDF, JPG, PNG and DOCX documents are accepted")
    original_name = Path(file.filename or "document").name[:250]
    stored_name = f"{uuid.uuid4().hex}{ALLOWED_TYPES[content_type]}"
    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    target = UPLOAD_ROOT / stored_name
    size=0
    try:
        with target.open("wb") as out:
            while True:
                chunk=await file.read(1024*1024)
                if not chunk: break
                size += len(chunk)
                if size > MAX_DOCUMENT_BYTES:
                    out.close(); target.unlink(missing_ok=True)
                    raise HTTPException(413, "Document exceeds the 10 MB upload limit")
                out.write(chunk)
        record=models.AdminStudentDocument(institution_id=student.institution_id,student_id=student.id,
            document_type=document_type.strip()[:80] or "Other", original_name=original_name,
            stored_name=stored_name,content_type=content_type,size_bytes=size,uploaded_by=user.id)
        db.add(record); db.flush()
        admin_audit(db,user,"STUDENT_DOCUMENT_UPLOAD","STUDENT_DOCUMENT",record.id,
                    {"student_id":student.id,"document_type":record.document_type,"file_name":original_name},student.institution_id)
        db.commit(); db.refresh(record)
        return serialize(record)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

@router.get("/documents/{document_id}/download")
def download_student_document(document_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    doc=db.get(models.AdminStudentDocument,document_id)
    if not doc or (user.institution_id and doc.institution_id != user.institution_id):
        raise HTTPException(404,"Document not found")
    path=UPLOAD_ROOT / doc.stored_name
    if not path.is_file(): raise HTTPException(404,"Document file is unavailable on this server")
    return FileResponse(path, media_type=doc.content_type, filename=doc.original_name)

@router.delete("/documents/{document_id}")
def delete_student_document(document_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    doc=db.get(models.AdminStudentDocument,document_id)
    if not doc or (user.institution_id and doc.institution_id != user.institution_id):
        raise HTTPException(404,"Document not found")
    path=UPLOAD_ROOT / doc.stored_name
    if path.exists(): path.unlink()
    snapshot=serialize(doc); db.delete(doc)
    admin_audit(db,user,"STUDENT_DOCUMENT_DELETE","STUDENT_DOCUMENT",document_id,snapshot,doc.institution_id)
    db.commit()
    return {"deleted": True}

@router.get("/faculty")
def faculty_users(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    role = db.scalar(select(models.Role).where(models.Role.key == "FACULTY"))
    if not role: return []
    stmt=select(models.User).where(models.User.role_id==role.id,models.User.is_active.is_(True))
    if user.institution_id: stmt=stmt.where(models.User.institution_id==user.institution_id)
    output=[]
    for row in db.scalars(stmt.order_by(models.User.full_name)).all():
        profile=db.scalar(select(models.FacultyProfile).where(models.FacultyProfile.user_id==row.id))
        output.append({"id":row.id,"full_name":row.full_name,"email":row.email,"employee_id":profile.employee_id if profile else None})
    return output

@router.get("/classes")
def list_classes(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt=institution_filter(select(models.FacultyClass),models.FacultyClass,user)
    result=[]
    for cls in db.scalars(stmt.order_by(models.FacultyClass.weekday,models.FacultyClass.start_time)).all():
        faculty=db.get(models.User,cls.faculty_user_id)
        count=db.scalar(select(func.count(models.FacultyClassStudent.id)).where(models.FacultyClassStudent.class_id==cls.id)) or 0
        item=serialize(cls); item.update({"faculty_name":faculty.full_name if faculty else "Unassigned","student_count":count})
        result.append(item)
    return result

@router.post("/classes")
def create_class(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    required=["title","course","batch","semester","subject","weekday","start_time","end_time","faculty_user_id"]
    missing=[k for k in required if not str(payload.get(k) or "").strip()]
    if missing: raise HTTPException(422,"Missing fields: "+", ".join(missing))
    target_institution_id = user.institution_id or payload.get("institution_id")
    if not target_institution_id:
        raise HTTPException(422, "Select an institution before creating a class")
    target_institution_id = int(target_institution_id)
    if not db.get(models.Institution, target_institution_id):
        raise HTTPException(404, "Institution not found")
    if user.institution_id and target_institution_id != user.institution_id:
        raise HTTPException(403, "You cannot create a class for another institution")
    faculty=db.get(models.User,int(payload["faculty_user_id"]))
    faculty_role=db.get(models.Role,faculty.role_id) if faculty and faculty.role_id else None
    if not faculty or not faculty.is_active or not faculty_role or faculty_role.key!="FACULTY" or faculty.institution_id!=target_institution_id:
        raise HTTPException(422,"Select an active Faculty account from this institution")
    cls=models.FacultyClass(institution_id=target_institution_id,
        faculty_user_id=faculty.id,title=payload["title"],course=payload["course"],batch=payload["batch"],
        semester=payload["semester"],subject=payload["subject"],room=payload.get("room"),
        weekday=payload["weekday"],start_time=payload["start_time"],end_time=payload["end_time"],is_active=True)
    db.add(cls)
    try:
        db.flush()
        ids=payload.get("student_ids") or []
        for sid in set(int(x) for x in ids):
            student=get_student(sid,user,db)
            db.add(models.FacultyClassStudent(class_id=cls.id,student_id=student.id))
        admin_audit(db,user,"CLASS_CREATE","FACULTY_CLASS",cls.id,{"faculty_user_id":faculty.id,"student_count":len(set(ids))},cls.institution_id)
        db.commit(); db.refresh(cls)
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409,"A class or student allocation conflicts with existing data") from exc
    return serialize(cls)

@router.patch("/classes/{class_id}")
def update_class(class_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    cls=db.get(models.FacultyClass,class_id)
    if not cls or (user.institution_id and cls.institution_id!=user.institution_id): raise HTTPException(404,"Class not found")
    fields={"title","course","batch","semester","subject","room","weekday","start_time","end_time","is_active"}
    changes={k:v for k,v in payload.items() if k in fields}
    if "faculty_user_id" in payload:
        faculty=db.get(models.User,int(payload["faculty_user_id"]))
        role=db.get(models.Role,faculty.role_id) if faculty and faculty.role_id else None
        if not faculty or not faculty.is_active or not role or role.key!="FACULTY" or (user.institution_id and faculty.institution_id!=user.institution_id):
            raise HTTPException(422,"Invalid active Faculty assignment")
        changes["faculty_user_id"]=faculty.id
    for k,v in changes.items(): setattr(cls,k,v)
    if "student_ids" in payload:
        db.query(models.FacultyClassStudent).filter(models.FacultyClassStudent.class_id==cls.id).delete()
        for sid in set(int(x) for x in payload["student_ids"]):
            student=get_student(sid,user,db); db.add(models.FacultyClassStudent(class_id=cls.id,student_id=student.id))
    admin_audit(db,user,"CLASS_UPDATE","FACULTY_CLASS",cls.id,changes,cls.institution_id)
    db.commit(); db.refresh(cls); return serialize(cls)

@router.delete("/classes/{class_id}")
def delete_class(class_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    cls=db.get(models.FacultyClass,class_id)
    if not cls or (user.institution_id and cls.institution_id!=user.institution_id): raise HTTPException(404,"Class not found")
    snapshot=serialize(cls); db.delete(cls)
    admin_audit(db,user,"CLASS_DELETE","FACULTY_CLASS",class_id,snapshot,cls.institution_id)
    try: db.commit()
    except IntegrityError as exc:
        db.rollback(); raise HTTPException(409,"Class is referenced by academic records and cannot be deleted") from exc
    return {"deleted":True}

@router.get("/attendance-monitoring")
def attendance_monitoring(attendance_date: date = date.today(), class_id: int | None = None,
                          user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt=select(models.StudentClassAttendance,models.Student,models.FacultyClass).join(
        models.Student,models.Student.id==models.StudentClassAttendance.student_id).join(
        models.FacultyClass,models.FacultyClass.id==models.StudentClassAttendance.class_id)
    stmt=stmt.where(models.StudentClassAttendance.attendance_date==attendance_date)
    if user.institution_id: stmt=stmt.where(models.StudentClassAttendance.institution_id==user.institution_id)
    if class_id: stmt=stmt.where(models.StudentClassAttendance.class_id==class_id)
    return [{"id":a.id,"date":a.attendance_date.isoformat(),"student_no":s.student_no,"student_name":s.full_name,
        "class_id":c.id,"class_name":c.title,"subject":c.subject,"status":a.status,"note":a.note}
        for a,s,c in db.execute(stmt.order_by(models.FacultyClass.title,models.Student.student_no)).all()]

@router.get("/notices")
def list_notices(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt=institution_filter(select(models.FacultyNotice),models.FacultyNotice,user)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.FacultyNotice.published_at.desc())).all()]

@router.post("/notices")
def create_notice(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    title=str(payload.get("title") or "").strip(); message=str(payload.get("message") or "").strip()
    audience=str(payload.get("audience") or "All")
    if len(title)<3 or len(message)<5: raise HTTPException(422,"Enter a title and message")
    if audience not in {"Student","Faculty","All"}: raise HTTPException(422,"Audience must be Student, Faculty or All")
    row=models.FacultyNotice(institution_id=user.institution_id,title=title,message=message,audience=audience,is_active=True)
    db.add(row); db.flush(); admin_audit(db,user,"NOTICE_CREATE","NOTICE",row.id,{"audience":audience},row.institution_id)
    db.commit(); db.refresh(row); return serialize(row)

@router.patch("/notices/{notice_id}")
def update_notice(notice_id:int,payload:dict,user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_admin(user,db); row=db.get(models.FacultyNotice,notice_id)
    if not row or (user.institution_id and row.institution_id!=user.institution_id): raise HTTPException(404,"Notice not found")
    for k in ("title","message","audience","is_active"):
        if k in payload: setattr(row,k,payload[k])
    admin_audit(db,user,"NOTICE_UPDATE","NOTICE",row.id,payload,row.institution_id); db.commit(); db.refresh(row); return serialize(row)

@router.delete("/notices/{notice_id}")
def delete_notice(notice_id:int,user:models.User=Depends(get_current_user),db:Session=Depends(get_db)):
    require_admin(user,db); row=db.get(models.FacultyNotice,notice_id)
    if not row or (user.institution_id and row.institution_id!=user.institution_id): raise HTTPException(404,"Notice not found")
    snapshot=serialize(row); db.delete(row); admin_audit(db,user,"NOTICE_DELETE","NOTICE",notice_id,snapshot,row.institution_id); db.commit(); return {"deleted":True}

@router.get("/reports/students")
def student_report(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt=select(models.Student.status,func.count(models.Student.id)).group_by(models.Student.status)
    if user.institution_id: stmt=stmt.where(models.Student.institution_id==user.institution_id)
    status_rows=[{"status":key or "Unknown","count":count} for key,count in db.execute(stmt).all()]
    course_stmt=select(models.Student.course,func.count(models.Student.id)).group_by(models.Student.course)
    if user.institution_id: course_stmt=course_stmt.where(models.Student.institution_id==user.institution_id)
    course_rows=[{"course":key or "Unassigned","count":count} for key,count in db.execute(course_stmt).all()]
    return {"by_status":status_rows,"by_course":course_rows,"total":sum(x["count"] for x in status_rows)}

@router.get("/reports/academics")
def academic_report(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_admin(user, db)
    stmt=select(models.FacultyClass.course,models.FacultyClass.batch,func.count(models.FacultyClass.id)).group_by(
        models.FacultyClass.course,models.FacultyClass.batch)
    if user.institution_id: stmt=stmt.where(models.FacultyClass.institution_id==user.institution_id)
    classes=[{"course":course,"batch":batch,"classes":count} for course,batch,count in db.execute(stmt).all()]
    return {"classes":classes,"attendance_today":db.scalar(select(func.count(models.StudentClassAttendance.id)).where(
        models.StudentClassAttendance.attendance_date==date.today(),
        models.StudentClassAttendance.institution_id==user.institution_id if user.institution_id else models.StudentClassAttendance.id>0)) or 0}


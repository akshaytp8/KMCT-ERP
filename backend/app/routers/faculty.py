"""Faculty, HOD and Principal APIs for academic activity and approval workflows."""
import math
from datetime import date, datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..core.dependencies import get_current_user, serialize, write_audit

router = APIRouter(prefix="/api/faculty", tags=["Faculty / HOD / Principal"])

COFF_VALID_DAYS = 30
COFF_PENDING_STATUSES = ("Pending", "Pending L1", "Pending L2")
COFF_ACTIVE_STATUSES = ("Approved",) + COFF_PENDING_STATUSES


def _india_today() -> date:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date()


def _coff_expiry(credit: models.HRCOffCredit) -> date:
    return credit.earned_date + timedelta(days=COFF_VALID_DAYS)


def role_key(user: models.User, db: Session) -> str:
    role = db.get(models.Role, user.role_id) if user.role_id else None
    return role.key if role else ""


def require_faculty(user: models.User, db: Session):
    if role_key(user, db) not in {"FACULTY", "SUPERADMIN"}:
        raise HTTPException(403, "Faculty access required")
    return user


def require_reviewer(user: models.User, db: Session):
    role = role_key(user, db)
    if role not in {"HOD", "PRINCIPAL", "SUPERADMIN"}:
        raise HTTPException(403, "HOD or Principal access required")
    return role


def faculty_profile(user: models.User, db: Session):
    profile = db.scalar(select(models.FacultyProfile).where(models.FacultyProfile.user_id == user.id))
    if not profile:
        raise HTTPException(409, "No employee profile is linked to this faculty account. Ask HR Admin to link the account.")
    return profile


def class_scope(user: models.User, db: Session, class_id: int):
    obj = db.get(models.FacultyClass, class_id)
    if not obj or (user.institution_id and obj.institution_id != user.institution_id):
        raise HTTPException(404, "Class not found")
    role = role_key(user, db)
    if role == "FACULTY" and obj.faculty_user_id != user.id:
        raise HTTPException(403, "You are not assigned to this class")
    return obj


def current_employee(user: models.User, db: Session):
    return db.get(models.Employee, faculty_profile(user, db).employee_id)


def audit(db, user, action, entity, entity_id, details=None, institution_id=None):
    write_audit(db, user, action, entity, entity_id, details or {}, institution_id or user.institution_id)


def leave_type_display_name(leave_type: models.HRLeaveType):
    if leave_type.faculty_type == "ALL":
        return leave_type.name
    category = "Non-teaching" if leave_type.faculty_type == "NON_TEACHING" else "Teaching"
    return f"{leave_type.name} ({category})"


@router.post("/profiles/link")
def link_faculty_profile(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = role_key(user, db)
    if role not in {"HR_ADMIN", "SUPERADMIN"}:
        raise HTTPException(403, "Only HR Admin or Super Admin can link an employee to a faculty login")
    target_user = db.get(models.User, int(payload.get("user_id", 0)))
    employee = db.get(models.Employee, int(payload.get("employee_id", 0)))
    if not target_user or not employee:
        raise HTTPException(404, "Faculty user or employee record not found")
    target_role = role_key(target_user, db)
    if target_role != "FACULTY":
        raise HTTPException(422, "The selected user must have the FACULTY role")
    if user.institution_id and (employee.institution_id != user.institution_id or target_user.institution_id != user.institution_id):
        raise HTTPException(403, "The user and employee must belong to your institution")
    current = db.scalar(select(models.FacultyProfile).where(models.FacultyProfile.user_id == target_user.id))
    if current and current.employee_id != employee.id:
        raise HTTPException(409, "This faculty account is already linked to a different employee")
    other = db.scalar(select(models.FacultyProfile).where(models.FacultyProfile.employee_id == employee.id))
    if other and other.user_id != target_user.id:
        raise HTTPException(409, "This employee is already linked to another faculty account")
    if not current:
        current = models.FacultyProfile(user_id=target_user.id, employee_id=employee.id,
                                        institution_id=employee.institution_id)
        db.add(current)
    db.flush()
    audit(db, user, "FACULTY_PROFILE_LINK", "FACULTY_PROFILE", current.id,
          {"faculty_user_id": target_user.id, "employee_id": employee.id}, employee.institution_id)
    db.commit()
    db.refresh(current)
    return serialize(current)


@router.get("/dashboard")
def faculty_dashboard(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = role_key(user, db)
    if role == "FACULTY":
        profile = faculty_profile(user, db)
        classes = db.scalar(select(func.count(models.FacultyClass.id)).where(
            models.FacultyClass.faculty_user_id == user.id, models.FacultyClass.is_active.is_(True))) or 0
        students = db.scalar(select(func.count(func.distinct(models.FacultyClassStudent.student_id)))
            .join(models.FacultyClass, models.FacultyClass.id == models.FacultyClassStudent.class_id)
            .where(models.FacultyClass.faculty_user_id == user.id)) or 0
        pending_corrections = db.scalar(select(func.count(models.AttendanceCorrectionRequest.id)).where(
            models.AttendanceCorrectionRequest.requested_by == user.id,
            models.AttendanceCorrectionRequest.status == "Pending HOD")) or 0
        return {"classes": classes, "students": students, "pending_corrections": pending_corrections,
                "employee": serialize(db.get(models.Employee, profile.employee_id))}
    reviewer = require_reviewer(user, db)
    level = 1 if reviewer == "HOD" else 2 if reviewer == "PRINCIPAL" else 0
    status_value = "Pending L1" if level == 1 else "Pending L2"
    scope = models.HRLeaveRequest.institution_id == user.institution_id if user.institution_id else models.HRLeaveRequest.id > 0
    pending_leaves = db.scalar(select(func.count(models.HRLeaveRequest.id)).where(scope, models.HRLeaveRequest.status == status_value)) or 0
    scope_od = models.HRODRequest.institution_id == user.institution_id if user.institution_id else models.HRODRequest.id > 0
    pending_od = db.scalar(select(func.count(models.HRODRequest.id)).where(scope_od, models.HRODRequest.status == ("Pending L1" if level == 1 else "Pending L2"))) or 0
    scope_coff = models.HRCOffCredit.institution_id == user.institution_id if user.institution_id else models.HRCOffCredit.id > 0
    pending_coff = db.scalar(select(func.count(models.HRCOffCredit.id)).where(scope_coff, models.HRCOffCredit.status == ("Pending L1" if level == 1 else "Pending L2"))) or 0
    return {"role": reviewer, "pending_leaves": pending_leaves, "pending_od": pending_od, "pending_coff": pending_coff}


@router.get("/profile")
def get_profile(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    profile = faculty_profile(user, db)
    employee = db.get(models.Employee, profile.employee_id)
    return {"user": {"id": user.id, "username": user.username, "full_name": user.full_name, "email": user.email},
            "employee": serialize(employee)}


@router.get("/classes")
def list_classes(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = role_key(user, db)
    if role == "FACULTY":
        stmt = select(models.FacultyClass).where(models.FacultyClass.faculty_user_id == user.id)
    else:
        require_reviewer(user, db)
        stmt = select(models.FacultyClass)
    if user.institution_id:
        stmt = stmt.where(models.FacultyClass.institution_id == user.institution_id)
    result = []
    for c in db.scalars(stmt.order_by(models.FacultyClass.weekday, models.FacultyClass.start_time)).all():
        d = serialize(c)
        d["student_count"] = db.scalar(select(func.count(models.FacultyClassStudent.id)).where(models.FacultyClassStudent.class_id == c.id)) or 0
        result.append(d)
    return result


@router.get("/timetable")
def timetable(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    return list_classes(user, db)


@router.get("/classes/{class_id}/students")
def class_students(class_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    class_scope(user, db, class_id)
    rows = db.execute(select(models.Student, models.FacultyClassStudent.id)
        .join(models.FacultyClassStudent, models.FacultyClassStudent.student_id == models.Student.id)
        .where(models.FacultyClassStudent.class_id == class_id)
        .order_by(models.Student.student_no)).all()
    return [{**serialize(student), "class_student_id": link_id} for student, link_id in rows]


@router.get("/students")
def faculty_students(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.Student).join(models.FacultyClassStudent, models.FacultyClassStudent.student_id == models.Student.id)\
        .join(models.FacultyClass, models.FacultyClass.id == models.FacultyClassStudent.class_id)\
        .where(models.FacultyClass.faculty_user_id == user.id)
    if user.institution_id:
        stmt = stmt.where(models.Student.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.distinct().order_by(models.Student.student_no)).all()]


@router.get("/students/{student_id}")
def faculty_student_profile(student_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    link = db.scalar(select(models.FacultyClassStudent).join(models.FacultyClass)
        .where(models.FacultyClassStudent.student_id == student_id, models.FacultyClass.faculty_user_id == user.id))
    if not link:
        raise HTTPException(404, "Student is not in your assigned classes")
    student = db.get(models.Student, student_id)
    return serialize(student)


@router.get("/attendance")
def get_student_attendance(class_id: int, attendance_date: date = date.today(),
                            user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    class_scope(user, db, class_id)
    students = db.execute(select(models.Student).join(models.FacultyClassStudent)
        .where(models.FacultyClassStudent.class_id == class_id).order_by(models.Student.student_no)).scalars().all()
    stmt = select(models.StudentClassAttendance).where(
        models.StudentClassAttendance.class_id == class_id,
        models.StudentClassAttendance.attendance_date == attendance_date)
    entries = {x.student_id: x for x in db.scalars(stmt).all()}
    return [{"student_id": s.id, "student_no": s.student_no, "full_name": s.full_name,
             "status": ("Present" if s.id not in entries or entries[s.id].status == "Not Marked" else entries[s.id].status),
             "note": entries[s.id].note if s.id in entries else None} for s in students]


@router.post("/attendance/mark")
def mark_student_attendance(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    class_id = int(payload.get("class_id", 0))
    cls = class_scope(user, db, class_id)
    day = date.fromisoformat(payload.get("attendance_date", date.today().isoformat()))
    records = payload.get("records", [])
    if not records:
        raise HTTPException(422, "Attendance records are required")
    for item in records:
        student_id = int(item.get("student_id", 0))
        enrolled = db.scalar(select(models.FacultyClassStudent).where(
            models.FacultyClassStudent.class_id == class_id, models.FacultyClassStudent.student_id == student_id))
        if not enrolled:
            raise HTTPException(422, f"Student {student_id} is not assigned to this class")
        state = item.get("status")
        if state not in {"Present", "Absent", "Late", "Excused"}:
            raise HTTPException(422, "Invalid attendance status")
        rec = db.scalar(select(models.StudentClassAttendance).where(
            models.StudentClassAttendance.class_id == class_id,
            models.StudentClassAttendance.student_id == student_id,
            models.StudentClassAttendance.attendance_date == day))
        if not rec:
            rec = models.StudentClassAttendance(institution_id=cls.institution_id, class_id=class_id,
                student_id=student_id, attendance_date=day, marked_by=user.id)
            db.add(rec)
        rec.status = state
        rec.note = item.get("note")
        rec.marked_by = user.id
    audit(db, user, "STUDENT_ATTENDANCE_MARK", "CLASS", class_id,
          {"date": day.isoformat(), "count": len(records)}, cls.institution_id)
    db.commit()
    return {"ok": True, "updated": len(records)}


@router.get("/attendance-corrections")
def list_attendance_corrections(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = role_key(user, db)
    if role == "FACULTY":
        stmt = select(models.AttendanceCorrectionRequest).where(models.AttendanceCorrectionRequest.requested_by == user.id)
    else:
        require_reviewer(user, db)
        stmt = select(models.AttendanceCorrectionRequest)
    if user.institution_id:
        stmt = stmt.where(models.AttendanceCorrectionRequest.institution_id == user.institution_id)
    result = []
    for r in db.scalars(stmt.order_by(models.AttendanceCorrectionRequest.id.desc())).all():
        d = serialize(r)
        st = db.get(models.Student, r.student_id)
        cl = db.get(models.FacultyClass, r.class_id)
        d.update({"student_name": st.full_name if st else "—", "student_no": st.student_no if st else "—",
                  "class_name": cl.title if cl else "—"})
        result.append(d)
    return result


@router.post("/attendance-corrections")
def create_attendance_correction(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    cls = class_scope(user, db, int(payload.get("class_id", 0)))
    student_id = int(payload.get("student_id", 0))
    enrolled = db.scalar(select(models.FacultyClassStudent).where(
        models.FacultyClassStudent.class_id == cls.id, models.FacultyClassStudent.student_id == student_id))
    if not enrolled:
        raise HTTPException(404, "Student not found in this class")
    day = date.fromisoformat(payload["attendance_date"])
    old = db.scalar(select(models.StudentClassAttendance).where(
        models.StudentClassAttendance.class_id == cls.id, models.StudentClassAttendance.student_id == student_id,
        models.StudentClassAttendance.attendance_date == day))
    new_status = payload.get("requested_status")
    if new_status not in {"Present", "Absent", "Late", "Excused"}:
        raise HTTPException(422, "Invalid requested attendance status")
    if not payload.get("reason"):
        raise HTTPException(422, "Correction reason is required")
    obj = models.AttendanceCorrectionRequest(institution_id=cls.institution_id, class_id=cls.id,
        student_id=student_id, attendance_date=day, current_status=old.status if old else "Not Marked",
        requested_status=new_status, reason=payload["reason"], requested_by=user.id)
    db.add(obj)
    db.flush()
    audit(db, user, "ATTENDANCE_CORRECTION_REQUEST", "ATTENDANCE_CORRECTION", obj.id, {}, cls.institution_id)
    db.commit()
    db.refresh(obj)
    return serialize(obj)


@router.get("/assessments")
def list_assessments(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.InternalAssessment)
    if role_key(user, db) == "FACULTY":
        stmt = stmt.join(models.FacultyClass).where(models.FacultyClass.faculty_user_id == user.id)
    if user.institution_id:
        stmt = stmt.where(models.InternalAssessment.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.InternalAssessment.id.desc())).all()]


@router.post("/assessments")
def create_assessment(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    cls = class_scope(user, db, int(payload.get("class_id", 0)))
    obj = models.InternalAssessment(institution_id=cls.institution_id, class_id=cls.id,
        title=payload.get("title", "").strip(), assessment_type=payload.get("assessment_type", "Internal"),
        assessment_date=date.fromisoformat(payload["assessment_date"]) if payload.get("assessment_date") else None,
        max_marks=float(payload.get("max_marks", 100)), status="Draft", created_by=user.id)
    if not obj.title or obj.max_marks <= 0:
        raise HTTPException(422, "Assessment title and a positive maximum mark are required")
    db.add(obj)
    db.flush()
    audit(db, user, "ASSESSMENT_CREATE", "INTERNAL_ASSESSMENT", obj.id, {}, cls.institution_id)
    db.commit()
    db.refresh(obj)
    return serialize(obj)


@router.get("/assessments/{assessment_id}/marks")
def assessment_marks(assessment_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    assessment = db.get(models.InternalAssessment, assessment_id)
    if not assessment: raise HTTPException(404, "Assessment not found")
    class_scope(user, db, assessment.class_id)
    students = db.execute(select(models.Student).join(models.FacultyClassStudent)
        .where(models.FacultyClassStudent.class_id == assessment.class_id).order_by(models.Student.student_no)).scalars().all()
    marks = {x.student_id:x for x in db.scalars(select(models.AssessmentMark).where(models.AssessmentMark.assessment_id == assessment_id)).all()}
    return [{"student_id":s.id,"student_no":s.student_no,"full_name":s.full_name,
             "marks_obtained":marks[s.id].marks_obtained if s.id in marks else None,
             "remarks":marks[s.id].remarks if s.id in marks else ""} for s in students]


@router.post("/assessments/{assessment_id}/marks")
def upload_marks(assessment_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    assessment = db.get(models.InternalAssessment, assessment_id)
    if not assessment: raise HTTPException(404, "Assessment not found")
    cls = class_scope(user, db, assessment.class_id)
    if assessment.status == "Verified":
        raise HTTPException(409, "Verified marks are locked")
    for item in payload.get("marks", []):
        student_id = int(item.get("student_id", 0))
        if not db.scalar(select(models.FacultyClassStudent).where(
            models.FacultyClassStudent.class_id == cls.id, models.FacultyClassStudent.student_id == student_id)):
            raise HTTPException(422, "Student is not assigned to the assessment class")
        marks = float(item.get("marks_obtained", 0))
        if marks < 0 or marks > assessment.max_marks:
            raise HTTPException(422, "Marks must be within the assessment maximum")
        row = db.scalar(select(models.AssessmentMark).where(
            models.AssessmentMark.assessment_id == assessment_id, models.AssessmentMark.student_id == student_id))
        if not row:
            row = models.AssessmentMark(assessment_id=assessment_id, student_id=student_id)
            db.add(row)
        row.marks_obtained = marks
        row.remarks = item.get("remarks")
    if payload.get("submit"):
        assessment.status = "Submitted"
    audit(db, user, "MARKS_UPLOAD", "INTERNAL_ASSESSMENT", assessment.id,
          {"count": len(payload.get("marks", [])), "submitted": bool(payload.get("submit"))}, cls.institution_id)
    db.commit()
    return {"ok": True, "status": assessment.status}


@router.post("/assessments/{assessment_id}/verify")
def verify_marks(assessment_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_reviewer(user, db)
    if role_key(user, db) not in {"HOD", "SUPERADMIN"}:
        raise HTTPException(403, "Only HOD can verify submitted marks")
    assessment = db.get(models.InternalAssessment, assessment_id)
    if not assessment or (user.institution_id and assessment.institution_id != user.institution_id):
        raise HTTPException(404, "Assessment not found")
    if assessment.status != "Submitted":
        raise HTTPException(409, "Only submitted assessments can be verified")
    decision = payload.get("decision", "Verify")
    if decision not in {"Verify", "Reject"}:
        raise HTTPException(422, "Invalid verification decision")
    assessment.status = "Verified" if decision == "Verify" else "Rejected"
    audit(db, user, "MARKS_" + assessment.status.upper(), "INTERNAL_ASSESSMENT", assessment.id, {}, assessment.institution_id)
    db.commit()
    db.refresh(assessment)
    return serialize(assessment)


@router.get("/lesson-plans")
def list_lesson_plans(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.LessonPlan).where(models.LessonPlan.faculty_user_id == user.id)
    if user.institution_id: stmt = stmt.where(models.LessonPlan.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.LessonPlan.scheduled_date.desc())).all()]


@router.post("/lesson-plans")
def create_lesson_plan(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    cls = class_scope(user, db, int(payload.get("class_id", 0)))
    obj = models.LessonPlan(institution_id=cls.institution_id, class_id=cls.id, faculty_user_id=user.id,
        topic=payload.get("topic", "").strip(), learning_outcomes=payload.get("learning_outcomes"),
        scheduled_date=date.fromisoformat(payload["scheduled_date"]), resources=payload.get("resources"))
    if not obj.topic: raise HTTPException(422, "Lesson topic is required")
    db.add(obj)
    db.flush()
    audit(db, user, "LESSON_PLAN_CREATE", "LESSON_PLAN", obj.id, {}, cls.institution_id)
    db.commit()
    db.refresh(obj)
    return serialize(obj)


@router.get("/calendar")
def academic_calendar(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.AcademicCalendarEvent)
    if user.institution_id: stmt = stmt.where(models.AcademicCalendarEvent.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.AcademicCalendarEvent.start_date)).all()]


@router.get("/lms")
def list_lms_content(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.LMSContent).where(models.LMSContent.faculty_user_id == user.id)
    if user.institution_id: stmt = stmt.where(models.LMSContent.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.LMSContent.created_at.desc())).all()]


@router.post("/lms")
def create_lms_content(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    cls = class_scope(user, db, int(payload.get("class_id", 0)))
    obj = models.LMSContent(institution_id=cls.institution_id, class_id=cls.id, faculty_user_id=user.id,
        title=payload.get("title", "").strip(), content_type=payload.get("content_type", "Material"),
        description=payload.get("description"), resource_url=payload.get("resource_url"),
        due_date=date.fromisoformat(payload["due_date"]) if payload.get("due_date") else None)
    if not obj.title: raise HTTPException(422, "Title is required")
    db.add(obj)
    db.flush()
    audit(db, user, "LMS_CONTENT_CREATE", "LMS_CONTENT", obj.id, {}, cls.institution_id)
    db.commit()
    db.refresh(obj)
    return serialize(obj)


@router.get("/feedback")
def list_feedback(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.StudentFeedback).where(models.StudentFeedback.faculty_user_id == user.id)
    if user.institution_id: stmt = stmt.where(models.StudentFeedback.institution_id == user.institution_id)
    result = []
    for f in db.scalars(stmt.order_by(models.StudentFeedback.created_at.desc())).all():
        st = db.get(models.Student, f.student_id)
        d = serialize(f)
        d["student_name"] = st.full_name if st else "—"
        result.append(d)
    return result


@router.get("/notices")
def list_notices(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    stmt = select(models.FacultyNotice).where(models.FacultyNotice.is_active.is_(True))
    if user.institution_id: stmt = stmt.where(models.FacultyNotice.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.FacultyNotice.published_at.desc())).all()]


@router.get("/my-attendance")
def faculty_my_attendance(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    stmt = select(models.HRAttendance).where(models.HRAttendance.employee_id == employee.id)
    if user.institution_id:
        stmt = stmt.where(models.HRAttendance.institution_id == user.institution_id)
    rows = db.scalars(stmt.order_by(models.HRAttendance.attendance_date.desc()).limit(120)).all()
    return [{**serialize(row), "employee_no": employee.employee_no, "full_name": employee.full_name}
            for row in rows]


@router.get("/leave-balances")
def leave_balances(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    result = []
    leave_types = db.scalars(select(models.HRLeaveType).where(
        models.HRLeaveType.is_active.is_(True),
        or_(models.HRLeaveType.institution_id == user.institution_id,
            models.HRLeaveType.institution_id.is_(None)) if user.institution_id else models.HRLeaveType.id > 0,
        or_(models.HRLeaveType.faculty_type == "ALL",
            models.HRLeaveType.faculty_type == employee.faculty_type))).all()
    for leave_type in leave_types:
        balance = db.scalar(select(models.HRLeaveBalance).where(
            models.HRLeaveBalance.employee_id == employee.id, models.HRLeaveBalance.leave_type_id == leave_type.id))
        opening = balance.opening_balance if balance else 0
        credited = balance.credited if balance else 0
        used = balance.used if balance else 0
        result.append({"leave_type_id": leave_type.id, "leave_type": leave_type_display_name(leave_type),
            "available": max(opening + credited - used, 0), "opening_balance": opening, "credited": credited, "used": used})
    return result


@router.get("/leave-requests")
def own_leave_requests(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    stmt = select(models.HRLeaveRequest).where(models.HRLeaveRequest.employee_id == employee.id)
    rows = db.scalars(stmt.order_by(models.HRLeaveRequest.created_at.desc())).all()
    output = []
    for item in rows:
        leave_type = db.get(models.HRLeaveType, item.leave_type_id) if item.leave_type_id else None
        d = serialize(item)
        d["leave_type"] = leave_type_display_name(leave_type) if leave_type else "Leave"
        output.append(d)
    return output


@router.post("/leave-requests")
def apply_leave(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    leave_type_id = int(payload.get("leave_type_id", 0))
    leave_type = db.get(models.HRLeaveType, leave_type_id)
    if (not leave_type
            or not leave_type.is_active
            or (user.institution_id and leave_type.institution_id not in {None, user.institution_id})
            or leave_type.faculty_type not in {"ALL", employee.faculty_type}):
        raise HTTPException(422, "Select a valid leave type")
    start = date.fromisoformat(payload.get("start_date", ""))
    end = date.fromisoformat(payload.get("end_date", ""))
    if end < start:
        raise HTTPException(422, "End date cannot be before start date")
    days = float(payload.get("days", (end - start).days + 1))
    balance = db.scalar(select(models.HRLeaveBalance).where(
        models.HRLeaveBalance.employee_id == employee.id, models.HRLeaveBalance.leave_type_id == leave_type_id))
    available = (balance.opening_balance + balance.credited - balance.used) if balance else 0
    already_pending = db.scalar(select(func.coalesce(func.sum(models.HRLeaveRequest.days), 0)).where(
        models.HRLeaveRequest.employee_id == employee.id,
        models.HRLeaveRequest.leave_type_id == leave_type_id,
        models.HRLeaveRequest.status.in_(["Pending L1", "Pending L2"]))) or 0
    if days <= 0 or days > available - already_pending:
        raise HTTPException(422, f"Insufficient {leave_type.name} balance. Available: {max(available-already_pending,0):g} day(s).")
    if not payload.get("reason", "").strip():
        raise HTTPException(422, "Reason is required")
    obj = models.HRLeaveRequest(institution_id=employee.institution_id, employee_id=employee.id,
        leave_type_id=leave_type_id, start_date=start, end_date=end, days=days,
        reason=payload["reason"].strip(), status="Pending L1")
    db.add(obj)
    db.flush()
    audit(db, user, "LEAVE_APPLY", "HR_LEAVE", obj.id, {"days": days, "type": leave_type.name}, employee.institution_id)
    db.commit()
    db.refresh(obj)
    return serialize(obj)


@router.get("/my-od-coff")
def my_od_coff(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    od = db.scalars(select(models.HRODRequest).where(models.HRODRequest.employee_id == employee.id).order_by(models.HRODRequest.id.desc())).all()
    coff = db.scalars(select(models.HRCOffCredit).where(models.HRCOffCredit.employee_id == employee.id).order_by(models.HRCOffCredit.id.desc())).all()
    usages = db.scalars(select(models.HRCOffUtilisation).where(
        models.HRCOffUtilisation.employee_id == employee.id
    ).order_by(models.HRCOffUtilisation.id.desc())).all()
    today = _india_today()
    remaining_by_credit = _coff_remaining_by_credit(db, employee.id, today)
    approved_credits = [credit for credit in coff if credit.status == "Approved"]
    approved_usages = [usage for usage in usages if usage.status == "Approved"]
    available_by_credit = _remaining_after_future_approved_coff_usage(
        approved_credits, remaining_by_credit, approved_usages, today
    )
    pending_usages = [usage for usage in usages if usage.status in COFF_PENDING_STATUSES]
    credits = []
    for credit in coff:
        expiry = _coff_expiry(credit)
        remaining = remaining_by_credit.get(credit.id, 0)
        credits.append({
            **serialize(credit),
            "expires_on": expiry.isoformat(),
            "remaining_days": round(remaining if expiry >= today else 0, 2),
            "expired_days": round(remaining if expiry < today else 0, 2),
        })
    return {
        "od": [serialize(x) for x in od],
        "od_approved_days": len({x.od_date for x in od if x.status == "Approved"}),
        "coff": credits,
        "coff_usage": [serialize(x) for x in usages],
        "coff_balance": {
            "available_days": round(sum(
                available_by_credit.get(credit.id, 0)
                for credit in approved_credits if _coff_expiry(credit) >= today
            ), 2),
            "earned_days": round(sum(credit.days for credit in approved_credits), 2),
            "used_days": round(sum(usage.days for usage in approved_usages), 2),
            "expired_days": round(sum(
                remaining_by_credit.get(credit.id, 0)
                for credit in approved_credits if _coff_expiry(credit) < today
            ), 2),
            "pending_days": round(sum(usage.days for usage in pending_usages), 2),
        },
    }


def _remaining_after_future_approved_coff_usage(
    credits: list[models.HRCOffCredit],
    remaining_by_credit: dict[int, float],
    usages: list[models.HRCOffUtilisation],
    on_date: date,
) -> dict[int, float]:
    remaining = dict(remaining_by_credit)
    future_usages = sorted(
        (usage for usage in usages if usage.utilisation_date > on_date),
        key=lambda usage: (usage.utilisation_date, usage.id),
    )
    credits_by_expiry = sorted(
        credits,
        key=lambda credit: (_coff_expiry(credit), credit.earned_date, credit.id),
    )
    for usage in future_usages:
        days_to_allocate = max(float(usage.days), 0)
        eligible_credits = (
            credit for credit in credits_by_expiry
            if credit.earned_date <= usage.utilisation_date <= _coff_expiry(credit)
        )
        for credit in eligible_credits:
            allocated = min(remaining.get(credit.id, 0), days_to_allocate)
            remaining[credit.id] = remaining.get(credit.id, 0) - allocated
            days_to_allocate -= allocated
            if days_to_allocate <= 0:
                break
    return remaining


def _coff_remaining_by_credit(
    db: Session,
    employee_id: int,
    on_date: date,
    exclude_usage_id: int | None = None,
) -> dict[int, float]:
    credits = db.scalars(select(models.HRCOffCredit).where(
        models.HRCOffCredit.employee_id == employee_id,
        models.HRCOffCredit.status == "Approved",
        models.HRCOffCredit.earned_date <= on_date,
    ).order_by(models.HRCOffCredit.earned_date, models.HRCOffCredit.id)).all()
    remaining = {credit.id: max(float(credit.days), 0) for credit in credits}
    usage_stmt = select(models.HRCOffUtilisation).where(
        models.HRCOffUtilisation.employee_id == employee_id,
        models.HRCOffUtilisation.status.in_(COFF_ACTIVE_STATUSES),
        models.HRCOffUtilisation.utilisation_date <= on_date,
    )
    if exclude_usage_id is not None:
        usage_stmt = usage_stmt.where(models.HRCOffUtilisation.id != exclude_usage_id)
    usages = db.scalars(usage_stmt.order_by(
        models.HRCOffUtilisation.utilisation_date,
        models.HRCOffUtilisation.id,
    )).all()

    for usage in usages:
        days_to_allocate = max(float(usage.days), 0)
        eligible_credits = sorted(
            (credit for credit in credits
             if credit.earned_date <= usage.utilisation_date <= _coff_expiry(credit)),
            key=lambda credit: (_coff_expiry(credit), credit.earned_date, credit.id),
        )
        for credit in eligible_credits:
            allocated = min(remaining[credit.id], days_to_allocate)
            remaining[credit.id] -= allocated
            days_to_allocate -= allocated
            if days_to_allocate <= 0:
                break
    return remaining


def _available_coff_days(
    db: Session,
    employee_id: int,
    utilisation_date: date,
    exclude_usage_id: int | None = None,
) -> float:
    remaining = _coff_remaining_by_credit(
        db, employee_id, utilisation_date, exclude_usage_id
    )
    credits = db.scalars(select(models.HRCOffCredit).where(
        models.HRCOffCredit.employee_id == employee_id,
        models.HRCOffCredit.status == "Approved",
        models.HRCOffCredit.earned_date <= utilisation_date,
    )).all()
    return sum(
        max(remaining.get(credit.id, 0), 0)
        for credit in credits
        if utilisation_date <= _coff_expiry(credit)
    )


def _validate_coff_claim_date(earned_date: date, on_date: date):
    if earned_date > on_date:
        raise HTTPException(422, "Earned duty date cannot be in the future")
    if (on_date - earned_date).days > COFF_VALID_DAYS:
        raise HTTPException(
            422,
            "C-Off leave must be claimed within 30 calendar days of the extra-duty date.",
        )


@router.post("/my-od-coff")
def apply_od_coff(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    kind = payload.get("kind")
    try:
        request_date = date.fromisoformat(payload.get("date", ""))
    except (TypeError, ValueError):
        raise HTTPException(422, "Enter a valid request date")
    reason = str(payload.get("reason", "")).strip()
    if not reason:
        raise HTTPException(422, "Reason is required")
    if kind == "OD":
        obj = models.HRODRequest(institution_id=employee.institution_id, employee_id=employee.id,
            od_date=request_date, location=payload.get("location"),
            purpose=reason, status="Pending L1")
        db.add(obj); db.flush()
        audit(db, user, "OD_APPLY", "HR_OD", obj.id, {}, employee.institution_id)
    elif kind == "C-OFF":
        try:
            days = float(payload.get("days", 1))
        except (TypeError, ValueError):
            raise HTTPException(422, "C-Off days must be a positive number")
        if not math.isfinite(days) or days <= 0:
            raise HTTPException(422, "C-Off days must be a positive number")
        _validate_coff_claim_date(request_date, _india_today())
        obj = models.HRCOffCredit(institution_id=employee.institution_id, employee_id=employee.id,
            earned_date=request_date, days=days, reason=reason, status="Pending L1")
        db.add(obj); db.flush()
        audit(db, user, "COFF_APPLY", "HR_COFF", obj.id, {}, employee.institution_id)
    elif kind == "C-OFF-USE":
        try:
            days = float(payload.get("days", 1))
        except (TypeError, ValueError):
            raise HTTPException(422, "C-Off leave days must be a positive number")
        if not math.isfinite(days) or days <= 0:
            raise HTTPException(422, "C-Off leave days must be a positive number")
        available = _available_coff_days(db, employee.id, request_date)
        if days > available + 1e-9:
            raise HTTPException(
                422,
                f"Insufficient unexpired C-Off balance for {request_date.isoformat()}. Available: {max(available, 0):g} day(s).",
            )
        obj = models.HRCOffUtilisation(
            institution_id=employee.institution_id,
            employee_id=employee.id,
            utilisation_date=request_date,
            days=days,
            reason=reason,
            status="Pending L1",
        )
        db.add(obj); db.flush()
        audit(db, user, "COFF_USE_APPLY", "HR_COFF_UTILISATION", obj.id,
              {"days": days, "utilisation_date": request_date.isoformat()}, employee.institution_id)
    else:
        raise HTTPException(422, "Request kind must be OD, C-OFF, or C-OFF-USE")
    db.commit(); db.refresh(obj)
    return serialize(obj)


@router.get("/approvals")
def approvals(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    reviewer = require_reviewer(user, db)
    stage = "Pending L1" if reviewer == "HOD" else "Pending L2"
    def scoped(stmt, model):
        return stmt.where(model.institution_id == user.institution_id) if user.institution_id else stmt
    leaves = db.scalars(scoped(select(models.HRLeaveRequest).where(models.HRLeaveRequest.status == stage), models.HRLeaveRequest).order_by(models.HRLeaveRequest.created_at)).all()
    od_coff_statuses = ("Pending L1", "Pending") if reviewer == "HOD" else ("Pending L2",)
    ods = db.scalars(scoped(
        select(models.HRODRequest).where(models.HRODRequest.status.in_(od_coff_statuses)),
        models.HRODRequest,
    ).order_by(models.HRODRequest.id)).all()
    coffs = db.scalars(scoped(
        select(models.HRCOffCredit).where(models.HRCOffCredit.status.in_(od_coff_statuses)),
        models.HRCOffCredit,
    ).order_by(models.HRCOffCredit.id)).all()
    coff_usage_statuses = ("Pending L1", "Pending") if reviewer == "HOD" else ("Pending L2",)
    coff_usages = db.scalars(scoped(
        select(models.HRCOffUtilisation).where(
            models.HRCOffUtilisation.status.in_(coff_usage_statuses)
        ),
        models.HRCOffUtilisation,
    ).order_by(models.HRCOffUtilisation.id)).all()
    result = {"level": 1 if reviewer == "HOD" else 2, "leaves": [], "od": [], "coff": [],
              "coff_usage": [], "corrections": [], "assessments": []}
    for row in leaves:
        emp = db.get(models.Employee, row.employee_id)
        typ = db.get(models.HRLeaveType, row.leave_type_id) if row.leave_type_id else None
        d = serialize(row); d.update({"employee_name": emp.full_name if emp else "—",
            "employee_no": emp.employee_no if emp else "—", "leave_type": typ.name if typ else "Leave"})
        result["leaves"].append(d)
    for row in ods:
        emp = db.get(models.Employee, row.employee_id)
        d = serialize(row); d.update({"employee_name": emp.full_name if emp else "—", "employee_no": emp.employee_no if emp else "—"})
        result["od"].append(d)
    for row in coffs:
        emp = db.get(models.Employee, row.employee_id)
        d = serialize(row); d.update({"employee_name": emp.full_name if emp else "—", "employee_no": emp.employee_no if emp else "—"})
        result["coff"].append(d)
    for row in coff_usages:
        emp = db.get(models.Employee, row.employee_id)
        d = serialize(row); d.update({"employee_name": emp.full_name if emp else "—", "employee_no": emp.employee_no if emp else "—"})
        result["coff_usage"].append(d)
    if reviewer == "HOD":
        corrections = db.scalars(scoped(select(models.AttendanceCorrectionRequest).where(
            models.AttendanceCorrectionRequest.status == "Pending HOD"), models.AttendanceCorrectionRequest)).all()
        result["corrections"] = [serialize(x) for x in corrections]
        assessments = db.scalars(scoped(select(models.InternalAssessment).where(
            models.InternalAssessment.status == "Submitted"), models.InternalAssessment)).all()
        result["assessments"] = [serialize(x) for x in assessments]
    return result


@router.post("/approvals/{kind}/{request_id}/decision")
def process_approval(kind: str, request_id: int, payload: dict,
                     user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    reviewer = require_reviewer(user, db)
    level = 1 if reviewer == "HOD" else 2
    decision = payload.get("decision")
    if decision not in {"Approve", "Reject"}:
        raise HTTPException(422, "Decision must be Approve or Reject")
    models_by_kind = {"leave": models.HRLeaveRequest, "od": models.HRODRequest, "coff": models.HRCOffCredit,
                      "coff-use": models.HRCOffUtilisation,
                      "correction": models.AttendanceCorrectionRequest}
    if kind not in models_by_kind: raise HTTPException(404, "Unknown approval type")
    obj = db.get(models_by_kind[kind], request_id)
    if not obj or (user.institution_id and obj.institution_id != user.institution_id):
        raise HTTPException(404, "Approval request not found")
    if kind == "correction" and level != 1:
        raise HTTPException(403, "Attendance corrections are reviewed by HOD")
    expected = "Pending L1" if level == 1 else "Pending L2"
    if kind == "correction": expected = "Pending HOD"
    if kind in {"od", "coff", "coff-use"} and level == 1 and obj.status == "Pending":
        expected = "Pending"
    if obj.status != expected:
        raise HTTPException(409, f"Request is not awaiting Level {level} approval")
    if kind == "leave":
        if level == 1:
            obj.level1_by = user.id; obj.level1_at = datetime.utcnow()
            obj.status = "Pending L2" if decision == "Approve" else "Rejected"
        else:
            obj.level2_by = user.id; obj.level2_at = datetime.utcnow()
            obj.status = "Approved" if decision == "Approve" else "Rejected"
            if decision == "Approve":
                balance = db.scalar(select(models.HRLeaveBalance).where(
                    models.HRLeaveBalance.employee_id == obj.employee_id,
                    models.HRLeaveBalance.leave_type_id == obj.leave_type_id))
                if balance: balance.used += obj.days
    elif kind in {"od", "coff", "coff-use"}:
        if kind == "coff-use" and decision == "Approve":
            available = _available_coff_days(
                db, obj.employee_id, obj.utilisation_date, exclude_usage_id=obj.id
            )
            if obj.days > available + 1e-9:
                approved_credits = db.scalars(select(models.HRCOffCredit).where(
                    models.HRCOffCredit.employee_id == obj.employee_id,
                    models.HRCOffCredit.status == "Approved",
                    models.HRCOffCredit.earned_date <= obj.utilisation_date,
                )).all()
                has_expired_credit = any(
                    _coff_expiry(credit) < obj.utilisation_date
                    for credit in approved_credits
                )
                obj.status = "Expired" if available <= 1e-9 and has_expired_credit else "Rejected"
                audit(db, user, "COFF_USE_APPROVAL_CANCELLED", "HR_COFF_UTILISATION",
                      obj.id, {"available_days": max(available, 0), "requested_days": obj.days},
                      obj.institution_id)
                db.commit(); db.refresh(obj)
                return serialize(obj)
        if decision == "Approve":
            obj.status = "Pending L2" if level == 1 else "Approved"
        else:
            obj.status = "Rejected"
        if level == 2 and hasattr(obj, "approved_by"): obj.approved_by = user.id
        if kind == "od" and level == 2 and decision == "Approve":
            attendance = db.scalar(select(models.HRAttendance).where(
                models.HRAttendance.employee_id == obj.employee_id,
                models.HRAttendance.attendance_date == obj.od_date,
            ))
            if not attendance:
                attendance = models.HRAttendance(
                    institution_id=obj.institution_id,
                    employee_id=obj.employee_id,
                    attendance_date=obj.od_date,
                )
                db.add(attendance)
            attendance.status = "On Duty"
            attendance.source = "OD Approval"
            attendance.marked_by = user.id
    else:
        obj.status = "Approved" if decision == "Approve" else "Rejected"
        obj.reviewed_by = user.id; obj.reviewed_at = datetime.utcnow()
        if decision == "Approve":
            attendance = db.scalar(select(models.StudentClassAttendance).where(
                models.StudentClassAttendance.class_id == obj.class_id,
                models.StudentClassAttendance.student_id == obj.student_id,
                models.StudentClassAttendance.attendance_date == obj.attendance_date))
            if not attendance:
                attendance = models.StudentClassAttendance(institution_id=obj.institution_id, class_id=obj.class_id,
                    student_id=obj.student_id, attendance_date=obj.attendance_date, marked_by=user.id)
                db.add(attendance)
            attendance.status = obj.requested_status
    audit(db, user, f"{kind.upper()}_{decision.upper()}", kind.upper(), obj.id,
          {"level": level, "new_status": obj.status}, obj.institution_id)
    db.commit(); db.refresh(obj)
    return serialize(obj)


@router.get("/employees")
def reviewer_employees(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_reviewer(user, db)
    stmt = select(models.Employee)
    if user.institution_id: stmt = stmt.where(models.Employee.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.Employee.department, models.Employee.full_name)).all()]


@router.get("/appraisals")
def list_appraisal_reviews(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    reviewer = require_reviewer(user, db)
    stage = "Pending HOD" if reviewer == "HOD" else "Pending Principal"
    stmt = select(models.HRAppraisal).where(models.HRAppraisal.status == stage)
    if user.institution_id:
        stmt = stmt.where(models.HRAppraisal.institution_id == user.institution_id)
    rows = db.scalars(stmt.order_by(models.HRAppraisal.id.desc())).all()
    output = []
    for row in rows:
        employee = db.get(models.Employee, row.employee_id)
        item = serialize(row)
        item["employee_name"] = employee.full_name if employee else "—"
        item["employee_no"] = employee.employee_no if employee else "—"
        item["department"] = employee.department if employee else "—"
        output.append(item)
    return output


@router.post("/appraisals/{appraisal_id}/decision")
def review_appraisal(appraisal_id: int, payload: dict,
                     user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    reviewer = require_reviewer(user, db)
    appraisal = db.get(models.HRAppraisal, appraisal_id)
    if not appraisal or (user.institution_id and appraisal.institution_id != user.institution_id):
        raise HTTPException(404, "Appraisal record not found")
    decision = payload.get("decision")
    if decision not in {"Approve", "Reject"}:
        raise HTTPException(422, "Decision must be Approve or Reject")
    expected = "Pending HOD" if reviewer == "HOD" else "Pending Principal"
    if appraisal.status != expected:
        raise HTTPException(409, f"Appraisal is not awaiting {reviewer} review")
    rating = payload.get("rating")
    if decision == "Approve":
        try:
            rating = float(rating)
        except (TypeError, ValueError):
            raise HTTPException(422, "A rating from 1 to 5 is required")
        if rating < 1 or rating > 5:
            raise HTTPException(422, "Rating must be between 1 and 5")
        if reviewer == "HOD":
            appraisal.hod_rating = rating
            appraisal.status = "Pending Principal"
        else:
            appraisal.principal_rating = rating
            appraisal.status = "Pending HR"
    else:
        appraisal.status = "Rejected"
    write_audit(db, user, "APPRAISAL_" + reviewer + "_" + decision.upper(),
                "HR_APPRAISAL", appraisal.id,
                {"rating": rating if decision == "Approve" else None, "status": appraisal.status},
                appraisal.institution_id)
    db.commit()
    db.refresh(appraisal)
    return serialize(appraisal)


@router.get("/my-appraisals")
def my_appraisals(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    stmt = select(models.HRAppraisal).where(models.HRAppraisal.employee_id == employee.id)
    if user.institution_id:
        stmt = stmt.where(models.HRAppraisal.institution_id == user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.HRAppraisal.id.desc())).all()]


@router.post("/my-appraisals/{appraisal_id}/submit")
def submit_self_appraisal(appraisal_id: int, payload: dict,
                          user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_faculty(user, db)
    employee = current_employee(user, db)
    appraisal = db.get(models.HRAppraisal, appraisal_id)
    if not appraisal or appraisal.employee_id != employee.id:
        raise HTTPException(404, "Your appraisal record was not found")
    if appraisal.status not in {"Self Appraisal", "Awaiting Self Appraisal"}:
        raise HTTPException(409, "This appraisal is no longer awaiting self-appraisal")
    try:
        rating = float(payload.get("self_rating"))
    except (TypeError, ValueError):
        raise HTTPException(422, "A self-rating from 1 to 5 is required")
    if not 1 <= rating <= 5:
        raise HTTPException(422, "Rating must be between 1 and 5")
    appraisal.self_rating = rating
    appraisal.status = "Pending HOD"
    write_audit(db, user, "APPRAISAL_SELF_SUBMIT", "HR_APPRAISAL", appraisal.id,
                {"self_rating": rating}, appraisal.institution_id)
    db.commit()
    db.refresh(appraisal)
    return serialize(appraisal)

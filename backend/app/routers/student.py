"""Student self-service APIs. Every query is scoped to the authenticated student's linked record."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..core.dependencies import get_current_user, serialize, write_audit

router = APIRouter()


def get_student_context(user: models.User, db: Session):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key != "STUDENT":
        raise HTTPException(status_code=403, detail="Student Portal access required")
    link = db.scalar(select(models.StudentPortalProfile).where(models.StudentPortalProfile.user_id == user.id))
    if not link:
        raise HTTPException(status_code=404, detail="This student login is not linked to a student record. Contact the institution administrator.")
    student = db.get(models.Student, link.student_id)
    if not student or student.status.lower() not in {"active", "regular"}:
        raise HTTPException(status_code=403, detail="Student record is inactive")
    if user.institution_id and student.institution_id != user.institution_id:
        raise HTTPException(status_code=403, detail="Institution access mismatch")
    return student


def student_class_ids(db: Session, student_id: int):
    return select(models.FacultyClassStudent.class_id).where(models.FacultyClassStudent.student_id == student_id)


@router.get("/api/student/overview")
def student_overview(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    classes = db.scalars(select(models.FacultyClass).join(
        models.FacultyClassStudent, models.FacultyClassStudent.class_id == models.FacultyClass.id
    ).where(models.FacultyClassStudent.student_id == student.id, models.FacultyClass.is_active.is_(True))).all()
    class_ids = [c.id for c in classes]
    attendance = db.scalars(select(models.StudentClassAttendance).where(
        models.StudentClassAttendance.student_id == student.id).order_by(
        models.StudentClassAttendance.attendance_date.desc())).all()
    present = sum(1 for row in attendance if row.status.lower() == "present")
    attendance_pct = round((present / len(attendance)) * 100, 1) if attendance else 0
    assignments = db.scalars(select(models.FeeAssignment).where(models.FeeAssignment.student_id == student.id)).all()
    ledger = db.scalars(select(models.StudentLedger).where(models.StudentLedger.student_id == student.id)).all()
    billed = sum(float(x.debit or 0) for x in ledger)
    credited = sum(float(x.credit or 0) for x in ledger)
    if not ledger:
        billed = sum(float(x.amount or 0) for x in assignments)
    outstanding = max(billed - credited, 0)
    payments = db.scalars(select(models.Payment).where(
        models.Payment.student_id == student.id, models.Payment.status == "Success").order_by(
        models.Payment.paid_at.desc())).all()
    return {
        "student": serialize(student),
        "institution": serialize(db.get(models.Institution, student.institution_id)) if student.institution_id else None,
        "academic": {"course": student.course, "batch": student.batch,
                     "classes_count": len(classes), "subjects": sorted({c.subject for c in classes})},
        "attendance": {"total": len(attendance), "present": present,
                       "absent": sum(1 for x in attendance if x.status.lower() == "absent"),
                       "percentage": attendance_pct},
        "fees": {"billed": round(billed, 2), "paid": round(credited, 2),
                 "outstanding": round(outstanding, 2),
                 "due_assignments": sum(1 for x in assignments if x.status.lower() not in {"paid", "success"})},
        "payments_count": len(payments),
        "timetable_count": len(classes),
    }


@router.get("/api/student/profile")
def student_profile(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    return {"student": serialize(student), "user": {"full_name": user.full_name, "email": user.email,
            "username": user.username},
            "institution": serialize(db.get(models.Institution, student.institution_id)) if student.institution_id else None}


@router.get("/api/student/academic")
def student_academic(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    classes = db.scalars(select(models.FacultyClass).join(
        models.FacultyClassStudent, models.FacultyClassStudent.class_id == models.FacultyClass.id
    ).where(models.FacultyClassStudent.student_id == student.id, models.FacultyClass.is_active.is_(True))).all()
    return {"student": serialize(student), "classes": [serialize(c) for c in classes]}


@router.get("/api/student/timetable")
def student_timetable(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    rows = db.scalars(select(models.FacultyClass).join(
        models.FacultyClassStudent, models.FacultyClassStudent.class_id == models.FacultyClass.id
    ).where(models.FacultyClassStudent.student_id == student.id, models.FacultyClass.is_active.is_(True)).order_by(
        models.FacultyClass.weekday, models.FacultyClass.start_time)).all()
    return [serialize(x) for x in rows]


@router.get("/api/student/attendance")
def student_attendance(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    rows = db.execute(select(models.StudentClassAttendance, models.FacultyClass).join(
        models.FacultyClass, models.FacultyClass.id == models.StudentClassAttendance.class_id
    ).where(models.StudentClassAttendance.student_id == student.id).order_by(
        models.StudentClassAttendance.attendance_date.desc())).all()
    total = len(rows); present = sum(1 for a, _ in rows if a.status.lower() == "present")
    return {"summary": {"total": total, "present": present, "absent": total-present,
                         "percentage": round(present / total * 100, 1) if total else 0},
            "records": [{"attendance": serialize(a), "class": {"subject": c.subject, "title": c.title,
                         "course": c.course, "semester": c.semester}} for a, c in rows]}


@router.get("/api/student/fees")
def student_fees(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    assignments = db.scalars(select(models.FeeAssignment).where(
        models.FeeAssignment.student_id == student.id).order_by(models.FeeAssignment.due_date)).all()
    ledger = db.scalars(select(models.StudentLedger).where(
        models.StudentLedger.student_id == student.id).order_by(models.StudentLedger.entry_date.desc(), models.StudentLedger.id.desc())).all()
    payments = db.scalars(select(models.Payment).where(
        models.Payment.student_id == student.id).order_by(models.Payment.paid_at.desc())).all()
    heads = {h.id: h.name for h in db.scalars(select(models.FeeHead)).all()}
    matched = [{"assignment": serialize(assignment),
                "fee_head": heads.get(assignment.fee_head_id, "Fee head not linked")}
               for assignment in assignments]
    billed = sum(float(x.debit or 0) for x in ledger) if ledger else sum(float(x.amount or 0) for x in assignments)
    paid = sum(float(x.credit or 0) for x in ledger)
    return {"assignments": matched, "ledger": [serialize(x) for x in ledger],
            "payments": [serialize(x) for x in payments],
            "summary": {"billed": billed, "paid": paid, "outstanding": max(billed-paid, 0)},
            "opening_balance": sum(float(x.debit or 0)-float(x.credit or 0) for x in ledger
                                    if "OPENING" in (x.entry_type or "").upper())}


@router.get("/api/student/scholarships")
def student_scholarships(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    schemes = db.scalars(select(models.ScholarshipScheme).where(
        models.ScholarshipScheme.institution_id == student.institution_id,
        models.ScholarshipScheme.is_active.is_(True)).order_by(models.ScholarshipScheme.name)).all()
    applications = db.scalars(select(models.StudentScholarshipApplication).where(
        models.StudentScholarshipApplication.student_id == student.id).order_by(
        models.StudentScholarshipApplication.submitted_at.desc())).all()
    scheme_names = {x.id: x.name for x in schemes}
    return {"schemes": [serialize(x) for x in schemes],
            "applications": [{**serialize(x), "scheme_name": scheme_names.get(x.scheme_id, "Scholarship scheme")} for x in applications]}


@router.post("/api/student/scholarships/apply")
def apply_scholarship(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    scheme = db.get(models.ScholarshipScheme, int(payload.get("scheme_id") or 0))
    if not scheme or not scheme.is_active or scheme.institution_id != student.institution_id:
        raise HTTPException(status_code=404, detail="Scholarship scheme not found")
    reason = str(payload.get("reason") or "").strip()
    if len(reason) < 10:
        raise HTTPException(status_code=422, detail="Please provide at least 10 characters explaining your application")
    existing = db.scalar(select(models.StudentScholarshipApplication).where(
        models.StudentScholarshipApplication.student_id == student.id,
        models.StudentScholarshipApplication.scheme_id == scheme.id,
        models.StudentScholarshipApplication.status.in_(["Pending", "Under Review", "Approved"])))
    if existing:
        raise HTTPException(status_code=409, detail="An active application already exists for this scheme")
    obj = models.StudentScholarshipApplication(institution_id=student.institution_id,
        student_id=student.id, scheme_id=scheme.id, reason=reason, status="Pending")
    db.add(obj); db.flush()
    write_audit(db, user, "SCHOLARSHIP_APPLY", "STUDENT_SCHOLARSHIP", obj.id,
                {"scheme_id": scheme.id}, student.institution_id)
    db.commit(); db.refresh(obj)
    return serialize(obj)


@router.get("/api/student/notices")
def student_notices(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    stmt = select(models.FacultyNotice).where(models.FacultyNotice.is_active.is_(True),
        models.FacultyNotice.audience.in_(["Student", "Students", "All", "Everyone"]))
    if student.institution_id:
        stmt = stmt.where(models.FacultyNotice.institution_id == student.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.FacultyNotice.published_at.desc())).all()]


@router.get("/api/student/online-payment/status")
def online_payment_status(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    config = db.scalar(select(models.PaymentGatewayConfig).where(
        models.PaymentGatewayConfig.institution_id == student.institution_id,
        models.PaymentGatewayConfig.is_active.is_(True)))
    # A merchant record alone is not a gateway integration. Do not report payment as ready until
    # server-side initiation and signed callback verification have been implemented and configured.
    return {"configured": bool(config), "gateway_name": config.gateway_name if config else None,
            "available": False,
            "message": "Online payment is not enabled yet. Please contact the Finance Office for payment instructions."}


@router.post("/api/student/online-payment/create")
def create_online_payment(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    get_student_context(user, db)
    raise HTTPException(status_code=503, detail="Online payment gateway integration is not enabled. No payment has been initiated or recorded.")


@router.get("/api/student/support")
def support_tickets(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    rows = db.scalars(select(models.StudentSupportTicket).where(
        models.StudentSupportTicket.student_id == student.id).order_by(models.StudentSupportTicket.created_at.desc())).all()
    return [serialize(x) for x in rows]


@router.post("/api/student/support")
def create_support_ticket(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    student = get_student_context(user, db)
    subject = str(payload.get("subject") or "").strip()
    message = str(payload.get("message") or "").strip()
    category = str(payload.get("category") or "General").strip()[:80]
    if len(subject) < 4 or len(message) < 10:
        raise HTTPException(status_code=422, detail="Enter a subject and a message of at least 10 characters")
    obj = models.StudentSupportTicket(institution_id=student.institution_id, student_id=student.id,
        subject=subject, category=category, message=message, status="Open")
    db.add(obj); db.flush()
    write_audit(db, user, "SUPPORT_TICKET_CREATE", "STUDENT_SUPPORT", obj.id,
                {"category": category}, student.institution_id)
    db.commit(); db.refresh(obj)
    return serialize(obj)

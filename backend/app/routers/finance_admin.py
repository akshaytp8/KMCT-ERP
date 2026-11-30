"""Finance Admin APIs: fee setup, student ledger, collections and finance configuration."""
from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..core.dependencies import get_current_user, require_superadmin, serialize, write_audit, parse_value

router = APIRouter()

FINANCE_RESOURCES = {
    "fee-categories": (models.FeeCategory, ["institution_id", "name", "description", "is_active"]),
    "fee-heads": (models.FeeHead, ["institution_id", "category_id", "name", "fee_type", "is_active"]),
    "fee-structures": (models.FeeStructure, ["institution_id", "course_id", "fee_head_id", "amount", "due_date", "academic_year", "is_active"]),
    "installments": (models.FeeInstallment, ["fee_structure_id", "label", "amount", "due_date"]),
    "scholarships": (models.ScholarshipScheme, ["institution_id", "name", "category", "amount", "is_active"]),
    "receipt-series": (models.ReceiptSeries, ["institution_id", "prefix", "next_number", "is_active"]),
    "chart-of-accounts": (models.ChartOfAccount, ["institution_id", "code", "name", "account_type", "is_active"]),
    "payment-gateways": (models.PaymentGatewayConfig, ["institution_id", "gateway_name", "merchant_id", "payment_mode", "is_sandbox", "is_active"]),
}


def finance_actor(user: models.User, db: Session):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key not in {"FINANCE_ADMIN", "SUPERADMIN"}:
        raise HTTPException(status_code=403, detail="Finance Admin access required")
    return role


@router.get("/api/finance/dashboard")
def finance_dashboard(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    inst_filter = user.institution_id
    billed_stmt = select(func.coalesce(func.sum(models.FeeAssignment.amount), 0))
    collected_stmt = select(func.coalesce(func.sum(models.Payment.amount), 0)).where(models.Payment.status == "Success")
    students_stmt = select(func.count(models.Student.id))
    structures_stmt = select(func.count(models.FeeStructure.id))
    payments_stmt = select(func.count(models.Payment.id))
    if inst_filter:
        billed_stmt = billed_stmt.where(models.FeeAssignment.institution_id == inst_filter)
        collected_stmt = collected_stmt.where(models.Payment.institution_id == inst_filter)
        students_stmt = students_stmt.where(models.Student.institution_id == inst_filter)
        structures_stmt = structures_stmt.where(models.FeeStructure.institution_id == inst_filter)
        payments_stmt = payments_stmt.where(models.Payment.institution_id == inst_filter)
    billed = float(db.scalar(billed_stmt) or 0); collected = float(db.scalar(collected_stmt) or 0)
    monthly=[]; today=date.today()
    for offset in range(5,-1,-1):
        idx=today.year*12+today.month-1-offset; y,m=divmod(idx,12); m+=1
        start=date(y,m,1); end=date(y+1,1,1) if m==12 else date(y,m+1,1)
        stmt=select(func.coalesce(func.sum(models.Payment.amount),0)).where(
            models.Payment.status=="Success", models.Payment.paid_at>=datetime.combine(start,datetime.min.time()),
            models.Payment.paid_at<datetime.combine(end,datetime.min.time()))
        if inst_filter: stmt=stmt.where(models.Payment.institution_id==inst_filter)
        monthly.append({"month":f"{y}-{m:02d}","label":start.strftime("%Y-%m"),"amount":float(db.scalar(stmt) or 0)})
    return {"students":db.scalar(students_stmt) or 0,"billed":billed,"collected":collected,
            "outstanding":max(billed-collected,0),"monthly_collection":monthly,
            "fee_structures":db.scalar(structures_stmt) or 0,"payments_count":db.scalar(payments_stmt) or 0}


@router.get("/api/finance/courses")
def finance_courses(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db); stmt=select(models.Course)
    if user.institution_id: stmt=stmt.where(models.Course.institution_id==user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.Course.name)).all()]


@router.get("/api/finance/academic-masters")
def finance_academic_masters(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    result={}
    for key, model in [("institutions",models.Institution),("academic_years",models.AcademicYear),("courses",models.Course),("batches",models.Batch),("semesters",models.Semester)]:
        stmt=select(model)
        if user.institution_id and hasattr(model,"institution_id"): stmt=stmt.where(model.institution_id==user.institution_id)
        result[key]=[serialize(x) for x in db.scalars(stmt.order_by(model.id)).all()]
    return result


@router.post("/api/finance/fee-assignments")
def finance_create_assignment(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    student_id=int(payload.get("student_id") or 0); amount=float(payload.get("amount") or 0)
    student=db.get(models.Student,student_id)
    if not student or (user.institution_id and student.institution_id!=user.institution_id): raise HTTPException(404,"Student not found")
    if amount<=0: raise HTTPException(422,"Amount must be greater than zero")
    due_date=parse_value(models.FeeAssignment,"due_date",payload.get("due_date"))
    fee_head_id=int(payload.get("fee_head_id") or 0) or None
    if fee_head_id:
        head=db.get(models.FeeHead,fee_head_id)
        if not head or head.institution_id != student.institution_id:
            raise HTTPException(404,"Fee head not found")
    assignment=models.FeeAssignment(student_id=student.id,institution_id=student.institution_id,
        fee_head_id=fee_head_id,amount=amount,status="Unpaid",due_date=due_date)
    db.add(assignment); db.flush()
    db.add(models.StudentLedger(institution_id=student.institution_id,student_id=student.id,entry_type="FEE_ASSIGNED",
        reference=f"FEE-{assignment.id}",debit=amount,credit=0,narration=payload.get("narration") or "Fee assigned",entry_date=date.today()))
    write_audit(db,user,"FEE_ASSIGN","STUDENT",student.id,{"amount":amount,"assignment_id":assignment.id},student.institution_id)
    db.commit(); db.refresh(assignment); return serialize(assignment)


@router.get("/api/finance/students")
def finance_students(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db); stmt=select(models.Student)
    if user.institution_id: stmt=stmt.where(models.Student.institution_id==user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.Student.full_name)).all()]


@router.post("/api/finance/fee-structures/{structure_id}/assign")
def assign_fee_structure(structure_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    structure=db.get(models.FeeStructure,structure_id)
    if not structure or (user.institution_id and structure.institution_id != user.institution_id):
        raise HTTPException(404,"Fee structure not found")
    course=db.get(models.Course,structure.course_id) if structure.course_id else None
    stmt=select(models.Student).where(models.Student.institution_id==structure.institution_id)
    if course: stmt=stmt.where(models.Student.course==course.name)
    students=db.scalars(stmt).all()
    created=0
    for student in students:
        exists=db.scalar(select(models.FeeAssignment).where(models.FeeAssignment.student_id==student.id,
            models.FeeAssignment.institution_id==structure.institution_id,
            models.FeeAssignment.amount==structure.amount, models.FeeAssignment.due_date==structure.due_date))
        if not exists:
            db.add(models.FeeAssignment(student_id=student.id,institution_id=structure.institution_id,
                amount=structure.amount,status="Unpaid",due_date=structure.due_date))
            created+=1
    write_audit(db,user,"FEE_ASSIGN","FEE_STRUCTURE",structure.id,{"assigned_count":created},structure.institution_id)
    db.commit()
    return {"assigned_count":created,"message":f"Fee assigned to {created} student(s)."}


@router.get("/api/finance/ledger")
def finance_ledger(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    stmt=select(models.FeeAssignment, models.Student).join(models.Student, models.Student.id==models.FeeAssignment.student_id, isouter=True)
    if user.institution_id: stmt=stmt.where(models.FeeAssignment.institution_id==user.institution_id)
    return [{"id":a.id,"student_id":a.student_id,"student_no":st.student_no if st else "—",
             "student_name":st.full_name if st else "Unmapped student","amount":a.amount,"status":a.status,
             "due_date":a.due_date.isoformat() if a.due_date else None}
            for a,st in db.execute(stmt.order_by(models.FeeAssignment.id.desc())).all()]


@router.get("/api/finance/collection-report")
def finance_collection_report(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db); stmt=select(models.Payment, models.Student).join(models.Student, models.Student.id==models.Payment.student_id, isouter=True)
    if user.institution_id: stmt=stmt.where(models.Payment.institution_id==user.institution_id)
    return [{"id":p.id,"student_no":st.student_no if st else "—","student_name":st.full_name if st else "—",
             "amount":p.amount,"status":p.status,"paid_at":p.paid_at.isoformat() if p.paid_at else None}
            for p,st in db.execute(stmt.order_by(models.Payment.paid_at.desc())).all()]


@router.get("/api/finance/audit-logs")
def finance_audit_logs(limit: int = 200, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db); stmt=select(models.AuditLog)
    if user.institution_id: stmt=stmt.where(models.AuditLog.institution_id==user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(models.AuditLog.created_at.desc()).limit(min(limit,500))).all()]


@router.get("/api/finance/{resource}")
def finance_list(resource: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; stmt=select(model)
    if user.institution_id and "institution_id" in fields: stmt=stmt.where(model.institution_id==user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(model.id.desc())).all()]


@router.post("/api/finance/{resource}")
def finance_create(resource: str, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; data={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    if user.institution_id and "institution_id" in fields: data["institution_id"]=user.institution_id
    obj=model(**data); db.add(obj)
    try:
        db.flush(); write_audit(db,user,"CREATE",resource.upper(),obj.id,data,user.institution_id); db.commit(); db.refresh(obj)
    except IntegrityError:
        db.rollback(); raise HTTPException(409,"Record conflicts with existing data or a required relationship is missing")
    return serialize(obj)


@router.patch("/api/finance/{resource}/{record_id}")
def finance_update(resource: str, record_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; obj=db.get(model,record_id)
    if not obj or (user.institution_id and getattr(obj,"institution_id",user.institution_id)!=user.institution_id): raise HTTPException(404,"Record not found")
    changes={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    for k,v in changes.items(): setattr(obj,k,v)
    write_audit(db,user,"UPDATE",resource.upper(),obj.id,changes,user.institution_id)
    try: db.commit(); db.refresh(obj)
    except IntegrityError: db.rollback(); raise HTTPException(409,"Unable to update record")
    return serialize(obj)


@router.delete("/api/finance/{resource}/{record_id}")
def finance_delete(resource: str, record_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; obj=db.get(model,record_id)
    if not obj or (user.institution_id and getattr(obj,"institution_id",user.institution_id)!=user.institution_id): raise HTTPException(404,"Record not found")
    write_audit(db,user,"DELETE",resource.upper(),obj.id,{"record":serialize(obj)},user.institution_id)
    db.delete(obj); db.commit(); return {"ok":True}




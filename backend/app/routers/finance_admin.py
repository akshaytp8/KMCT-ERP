"""Finance Admin APIs: fee setup, student ledger, collections and finance configuration."""
from datetime import date, datetime, time
import math

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..core.dependencies import get_current_user, serialize, write_audit, parse_value

router = APIRouter()
OFFLINE_PAYMENT_MODES = {"Cash", "UPI", "Bank Transfer", "Cheque", "Demand Draft"}

FINANCE_RESOURCES = {
    "fee-categories": (models.FeeCategory, ["institution_id", "name", "description", "is_active"]),
    "fee-heads": (models.FeeHead, ["institution_id", "category_id", "name", "fee_type", "is_active"]),
    "fee-structures": (models.FeeStructure, ["institution_id", "course_id", "batch_id", "fee_head_id", "amount", "due_date", "academic_year", "is_active"]),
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


def _validate_fee_structure_batch(
    db: Session,
    batch_id: int | None,
    institution_id: int | None,
    course_id: int | None,
    *,
    require_active: bool = True,
):
    if not batch_id:
        raise HTTPException(422, "Select a batch from the Batch Master")
    batch = db.get(models.Batch, batch_id)
    if not batch:
        raise HTTPException(422, "Select a valid batch")
    if batch.institution_id != institution_id or batch.course_id != course_id:
        raise HTTPException(422, "The selected batch must belong to the chosen institution and course")
    if require_active and not batch.is_active:
        raise HTTPException(422, "Select an active batch")
    return batch


@router.get("/api/finance/dashboard")
def finance_dashboard(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    # Finance Admin is a central team serving every institution.
    inst_filter = None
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
    return [serialize(x) for x in db.scalars(stmt.order_by(models.Course.name)).all()]


@router.get("/api/finance/academic-masters")
def finance_academic_masters(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    result={}
    for key, model in [("institutions",models.Institution),("academic_years",models.AcademicYear),("courses",models.Course),("batches",models.Batch),("semesters",models.Semester)]:
        stmt=select(model)
        rows=[]
        for record in db.scalars(stmt.order_by(model.id)).all():
            item=serialize(record)
            institution_id=getattr(record,"institution_id",None)
            course_id=getattr(record,"course_id",None)
            if course_id:
                course=db.get(models.Course,course_id)
                item["course_name"]=course.name if course else None
                if not institution_id and course:
                    institution_id=course.institution_id
            if institution_id:
                institution=db.get(models.Institution,institution_id)
                item["institution_name"]=institution.name if institution else None
                item["institution_code"]=institution.code if institution else None
            rows.append(item)
        result[key]=rows
    return result


@router.post("/api/finance/fee-assignments")
def finance_create_assignment(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    student_id=int(payload.get("student_id") or 0); amount=float(payload.get("amount") or 0)
    student=db.get(models.Student,student_id)
    if not student: raise HTTPException(404,"Student not found")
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
    result = []
    for student in db.scalars(stmt.order_by(models.Student.full_name)).all():
        row = serialize(student)
        institution = db.get(models.Institution, student.institution_id) if student.institution_id else None
        row["institution_name"] = institution.name if institution else "Unassigned institution"
        row["institution_code"] = institution.code if institution else None
        result.append(row)
    return result


@router.get("/api/finance/students/search")
def finance_search_students(q: str = "", limit: int = 20,
                           user: models.User = Depends(get_current_user),
                           db: Session = Depends(get_db)):
    finance_actor(user, db)
    query = q.strip()
    if len(query) < 2:
        return []
    safe_query = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    stmt = (
        select(models.Student)
        .where(
            models.Student.student_no.ilike(f"{safe_query}%", escape="\\")
            | models.Student.full_name.ilike(f"{safe_query}%", escape="\\")
        )
        .order_by(models.Student.full_name, models.Student.id)
        .limit(min(max(limit, 1), 25))
    )
    results = []
    for student in db.scalars(stmt).all():
        row = serialize(student)
        institution = db.get(models.Institution, student.institution_id) if student.institution_id else None
        row["institution_name"] = institution.name if institution else "Unassigned institution"
        row["institution_code"] = institution.code if institution else None
        results.append(row)
    return results


@router.post("/api/finance/fee-structures/{structure_id}/assign")
def assign_fee_structure(structure_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    structure=db.get(models.FeeStructure,structure_id)
    if not structure:
        raise HTTPException(404,"Fee structure not found")
    course=db.get(models.Course,structure.course_id) if structure.course_id else None
    stmt=select(models.Student).where(models.Student.institution_id==structure.institution_id)
    if course: stmt=stmt.where(models.Student.course==course.name)
    batch=db.get(models.Batch,structure.batch_id) if structure.batch_id else None
    if batch: stmt=stmt.where(models.Student.batch==batch.label)
    students=db.scalars(stmt).all()
    created=0
    for student in students:
        exists=db.scalar(select(models.FeeAssignment).where(models.FeeAssignment.student_id==student.id,
            models.FeeAssignment.institution_id==structure.institution_id,
            models.FeeAssignment.amount==structure.amount, models.FeeAssignment.due_date==structure.due_date))
        if not exists:
            db.add(models.FeeAssignment(student_id=student.id,institution_id=structure.institution_id,
                fee_head_id=structure.fee_head_id,
                amount=structure.amount,status="Unpaid",due_date=structure.due_date))
            created+=1
    write_audit(db,user,"FEE_ASSIGN","FEE_STRUCTURE",structure.id,{"assigned_count":created},structure.institution_id)
    db.commit()
    return {"assigned_count":created,"message":f"Fee assigned to {created} student(s)."}


@router.get("/api/finance/ledger")
def finance_ledger(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    stmt=(select(models.FeeAssignment, models.Student, models.Institution)
          .join(models.Student, models.Student.id==models.FeeAssignment.student_id, isouter=True)
          .join(models.Institution, models.Institution.id==models.FeeAssignment.institution_id, isouter=True))
    return [{"id":a.id,"student_id":a.student_id,"student_no":st.student_no if st else "—",
             "student_name":st.full_name if st else "Unmapped student",
             "institution_name":inst.name if inst else "Unassigned institution",
             "amount":a.amount,"status":a.status,
             "due_date":a.due_date.isoformat() if a.due_date else None}
            for a,st,inst in db.execute(stmt.order_by(models.FeeAssignment.id.desc())).all()]


@router.post("/api/finance/offline-payments")
def finance_create_offline_payment(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    try:
        student_id = int(payload.get("student_id") or 0)
        amount = float(payload.get("amount") or 0)
        paid_date = date.fromisoformat(payload.get("paid_date") or date.today().isoformat())
    except (TypeError, ValueError):
        raise HTTPException(422, "Enter a valid student, amount, and payment date")
    if not math.isfinite(amount) or amount <= 0:
        raise HTTPException(422, "Amount must be greater than zero")
    payment_mode = str(payload.get("payment_mode") or "").strip()
    if payment_mode not in OFFLINE_PAYMENT_MODES:
        raise HTTPException(422, "Select a valid offline payment mode")
    student = db.get(models.Student, student_id)
    if not student:
        raise HTTPException(404, "Student not found")

    payment = models.Payment(
        student_id=student.id,
        institution_id=student.institution_id,
        amount=amount,
        status="Success",
        paid_at=datetime.combine(paid_date, time.min),
        payment_mode=payment_mode,
        payment_reference=(str(payload.get("payment_reference") or "").strip() or None),
        remarks=(str(payload.get("remarks") or "").strip() or None),
    )
    db.add(payment)
    db.flush()

    series = None
    if student.institution_id:
        series = db.scalar(
            select(models.ReceiptSeries)
            .where(
                models.ReceiptSeries.institution_id == student.institution_id,
                models.ReceiptSeries.is_active.is_(True),
            )
            .order_by(models.ReceiptSeries.id)
            .with_for_update()
        )
    if series:
        payment.receipt_number = f"{series.prefix}{series.next_number:06d}"
        series.next_number += 1
    else:
        institution = db.get(models.Institution, student.institution_id) if student.institution_id else None
        institution_code = institution.code if institution else "KMCT"
        payment.receipt_number = f"OFF-{institution_code}-{payment.id:06d}"

    db.add(models.StudentLedger(
        institution_id=student.institution_id,
        student_id=student.id,
        entry_type="FEE_PAYMENT",
        reference=payment.receipt_number,
        debit=0,
        credit=amount,
        narration=f"Offline payment · {payment_mode}" + (f" · {payment.remarks}" if payment.remarks else ""),
        entry_date=paid_date,
    ))
    assignments = db.scalars(
        select(models.FeeAssignment)
        .where(models.FeeAssignment.student_id == student.id)
        .order_by(
            models.FeeAssignment.due_date.is_(None),
            models.FeeAssignment.due_date,
            models.FeeAssignment.id,
        )
    ).all()
    remaining_credit = float(db.scalar(
        select(func.coalesce(func.sum(models.StudentLedger.credit), 0))
        .where(models.StudentLedger.student_id == student.id)
    ) or 0)
    for assignment in assignments:
        assigned_amount = float(assignment.amount or 0)
        allocated = min(remaining_credit, assigned_amount)
        if allocated >= assigned_amount:
            assignment.status = "Paid"
        elif allocated > 0:
            assignment.status = "Partially Paid"
        else:
            assignment.status = "Unpaid"
        remaining_credit = max(remaining_credit - assigned_amount, 0)
    write_audit(
        db, user, "OFFLINE_PAYMENT", "PAYMENT", payment.id,
        {
            "amount": amount,
            "payment_mode": payment_mode,
            "receipt_number": payment.receipt_number,
            "payment_reference": payment.payment_reference,
        },
        student.institution_id,
    )
    try:
        db.commit()
        db.refresh(payment)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Unable to issue a unique payment receipt; retry the payment entry")
    return {**serialize(payment), "student_no": student.student_no, "student_name": student.full_name}


@router.get("/api/finance/offline-payments/recent")
def finance_recent_offline_payments(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    stmt = (
        select(models.Payment, models.Student, models.Institution)
        .join(models.Student, models.Student.id == models.Payment.student_id, isouter=True)
        .join(models.Institution, models.Institution.id == models.Payment.institution_id, isouter=True)
        .where(
            models.Payment.status == "Success",
            models.Payment.payment_mode.in_(OFFLINE_PAYMENT_MODES),
        )
        .order_by(models.Payment.paid_at.desc(), models.Payment.id.desc())
        .limit(8)
    )
    return [
        {
            "id": payment.id,
            "student_no": student.student_no if student else "—",
            "student_name": student.full_name if student else "—",
            "institution_name": institution.name if institution else "Unassigned institution",
            "amount": payment.amount,
            "payment_mode": payment.payment_mode,
            "receipt_number": payment.receipt_number,
            "payment_reference": payment.payment_reference,
            "paid_at": payment.paid_at.isoformat() if payment.paid_at else None,
        }
        for payment, student, institution in db.execute(stmt).all()
    ]


@router.get("/api/finance/collection-report")
def finance_collection_report(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    stmt=(select(models.Payment, models.Student, models.Institution)
          .join(models.Student, models.Student.id==models.Payment.student_id, isouter=True)
          .join(models.Institution, models.Institution.id==models.Payment.institution_id, isouter=True))
    return [{"id":p.id,"student_no":st.student_no if st else "—","student_name":st.full_name if st else "—",
             "institution_name":inst.name if inst else "Unassigned institution",
             "amount":p.amount,"status":p.status,"paid_at":p.paid_at.isoformat() if p.paid_at else None,
             "payment_mode":p.payment_mode,"receipt_number":p.receipt_number,
             "payment_reference":p.payment_reference}
            for p,st,inst in db.execute(stmt.order_by(models.Payment.paid_at.desc())).all()]


@router.get("/api/finance/{resource}")
def finance_list(resource: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; stmt=select(model)
    output = []
    for record in db.scalars(stmt.order_by(model.id.desc())).all():
        item = serialize(record)
        institution_id = getattr(record, "institution_id", None)
        if institution_id:
            institution = db.get(models.Institution, institution_id)
            item["institution_name"] = institution.name if institution else None
            item["institution_code"] = institution.code if institution else None
        if resource == "fee-structures":
            batch = db.get(models.Batch, record.batch_id) if record.batch_id else None
            item["batch_label"] = batch.label if batch else record.academic_year
        if resource == "installments":
            structure = db.get(models.FeeStructure, record.fee_structure_id)
            item["institution_id"] = structure.institution_id if structure else None
            institution = db.get(models.Institution, structure.institution_id) if structure and structure.institution_id else None
            item["institution_name"] = institution.name if institution else None
            item["fee_structure_label"] = f"{institution.name if institution else 'Institution'} · {structure.academic_year or 'Fee structure'} · {structure.amount}" if structure else None
        output.append(item)
    return output


@router.post("/api/finance/{resource}")
def finance_create(resource: str, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]
    data={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    target_institution_id = payload.get("institution_id")
    if "institution_id" in fields:
        if not target_institution_id:
            raise HTTPException(422, "Select an institution before creating this record")
        target_institution_id = int(target_institution_id)
        if not db.get(models.Institution, target_institution_id):
            raise HTTPException(404, "Institution not found")
        data["institution_id"] = target_institution_id
    if resource == "fee-heads" and data.get("category_id"):
        category = db.get(models.FeeCategory, data["category_id"])
        if not category or category.institution_id != target_institution_id:
            raise HTTPException(422, "The selected fee category belongs to another institution")
    if resource == "fee-structures":
        course = db.get(models.Course, data.get("course_id")) if data.get("course_id") else None
        head = db.get(models.FeeHead, data.get("fee_head_id")) if data.get("fee_head_id") else None
        if not target_institution_id:
            raise HTTPException(422, "Select an institution for this fee structure")
        if course and course.institution_id != target_institution_id:
            raise HTTPException(422, "The selected course belongs to another institution")
        if head and head.institution_id != target_institution_id:
            raise HTTPException(422, "The selected fee head belongs to another institution")
        batch = _validate_fee_structure_batch(
            db, data.get("batch_id"), target_institution_id, data.get("course_id")
        )
        data["academic_year"] = batch.label
    if resource == "installments":
        structure = db.get(models.FeeStructure, data.get("fee_structure_id")) if data.get("fee_structure_id") else None
        if not structure:
            raise HTTPException(404, "Select a valid fee structure")
        target_institution_id = structure.institution_id
    obj=model(**data); db.add(obj)
    try:
        db.flush(); write_audit(db,user,"CREATE",resource.upper(),obj.id,data,target_institution_id); db.commit(); db.refresh(obj)
    except IntegrityError:
        db.rollback(); raise HTTPException(409,"Record conflicts with existing data or a required relationship is missing")
    return serialize(obj)


@router.patch("/api/finance/{resource}/{record_id}")
def finance_update(resource: str, record_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; obj=db.get(model,record_id)
    if not obj: raise HTTPException(404,"Record not found")
    changes={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    target_institution_id = changes.get("institution_id", getattr(obj, "institution_id", None))
    if resource == "fee-heads" and changes.get("category_id", obj.category_id):
        category = db.get(models.FeeCategory, changes.get("category_id", obj.category_id))
        if not category or category.institution_id != target_institution_id:
            raise HTTPException(422, "The selected fee category belongs to another institution")
    if resource == "fee-structures":
        course_id = changes.get("course_id", obj.course_id)
        head_id = changes.get("fee_head_id", obj.fee_head_id)
        course = db.get(models.Course, course_id) if course_id else None
        head = db.get(models.FeeHead, head_id) if head_id else None
        if course and course.institution_id != target_institution_id:
            raise HTTPException(422, "The selected course belongs to another institution")
        if head and head.institution_id != target_institution_id:
            raise HTTPException(422, "The selected fee head belongs to another institution")
        batch_id = changes.get("batch_id", obj.batch_id)
        if batch_id is not None:
            batch = _validate_fee_structure_batch(
                db,
                batch_id,
                target_institution_id,
                course_id,
                require_active="batch_id" in changes,
            )
            if "batch_id" in changes:
                changes["academic_year"] = batch.label
        elif "batch_id" in changes:
            _validate_fee_structure_batch(db, batch_id, target_institution_id, course_id)
    if resource == "installments":
        structure_id = changes.get("fee_structure_id", obj.fee_structure_id)
        structure = db.get(models.FeeStructure, structure_id)
        if not structure:
            raise HTTPException(404, "Select a valid fee structure")
        target_institution_id = structure.institution_id
    for k,v in changes.items(): setattr(obj,k,v)
    write_audit(db,user,"UPDATE",resource.upper(),obj.id,changes,target_institution_id)
    try: db.commit(); db.refresh(obj)
    except IntegrityError: db.rollback(); raise HTTPException(409,"Unable to update record")
    return serialize(obj)


@router.delete("/api/finance/{resource}/{record_id}")
def finance_delete(resource: str, record_id: int, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    finance_actor(user, db)
    if resource not in FINANCE_RESOURCES: raise HTTPException(404, "Unknown finance resource")
    model, fields=FINANCE_RESOURCES[resource]; obj=db.get(model,record_id)
    if not obj: raise HTTPException(404,"Record not found")
    record_institution_id = getattr(obj, "institution_id", None)
    if resource == "installments":
        structure = db.get(models.FeeStructure, obj.fee_structure_id)
        record_institution_id = structure.institution_id if structure else None
    write_audit(db,user,"DELETE",resource.upper(),obj.id,{"record":serialize(obj)},record_institution_id)
    db.delete(obj); db.commit(); return {"ok":True}




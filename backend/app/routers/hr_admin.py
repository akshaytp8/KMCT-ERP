"""HR Admin APIs: employees, attendance, leave settings, approvals, OD, C-Off and appraisal."""
import math
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models
from ..database import get_db
from ..core.dependencies import get_current_user, require_superadmin, serialize, write_audit, parse_value

router = APIRouter()

# Store punch times in India Standard Time (IST) independent of the Docker host timezone.
IST = timezone(timedelta(hours=5, minutes=30))

def india_now():
    return datetime.now(IST).replace(tzinfo=None)


def attendance_working_minutes(in_time: str, out_time: str) -> int:
    def parse_clock(value):
        for clock_format in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.strptime(value, clock_format)
            except ValueError:
                pass
        raise ValueError("Unsupported attendance time format")

    start = parse_clock(in_time)
    finish = parse_clock(out_time)
    if finish < start:
        finish += timedelta(days=1)
    return max(int((finish - start).total_seconds() // 60), 0)


def attendance_status_for_minutes(working_minutes: int) -> str:
    if working_minutes < 240:
        return "Absent"
    if working_minutes < 480:
        return "Half Day"
    return "Present"


def has_approved_od(db: Session, employee_id: int, attendance_date: date) -> bool:
    return db.scalar(select(models.HRODRequest.id).where(
        models.HRODRequest.employee_id == employee_id,
        models.HRODRequest.od_date == attendance_date,
        models.HRODRequest.status == "Approved",
    )) is not None


# HR Admin endpoints
def require_hr(user: models.User, db: Session):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key not in {"HR_ADMIN", "SUPERADMIN"}:
        raise HTTPException(403, "HR Admin access required")
    return role.key


def normalize_employee_faculty_type(value):
    if value in (None, ""):
        return None
    normalized = str(value).strip().upper().replace("-", "_").replace(" ", "_")
    normalized = {
        "TECHNICAL": "TEACHING",
        "NON_TECHNICAL": "NON_TEACHING",
    }.get(normalized, normalized)
    if normalized not in {"TEACHING", "NON_TEACHING"}:
        raise HTTPException(422, "Faculty type must be Teaching or Non-teaching")
    return normalized


def normalize_leave_faculty_type(value):
    normalized = str(value or "ALL").strip().upper().replace("-", "_").replace(" ", "_")
    normalized = {
        "TECHNICAL": "TEACHING",
        "NON_TECHNICAL": "NON_TEACHING",
    }.get(normalized, normalized)
    if normalized not in {"ALL", "TEACHING", "NON_TEACHING"}:
        raise HTTPException(422, "Select All, Teaching, or Non-teaching faculty")
    return normalized


def employee_leave_types(db: Session, employee: models.Employee):
    stmt = select(models.HRLeaveType).where(
        models.HRLeaveType.is_active.is_(True),
        or_(models.HRLeaveType.institution_id == employee.institution_id,
            models.HRLeaveType.institution_id.is_(None)),
        or_(models.HRLeaveType.faculty_type == "ALL",
            models.HRLeaveType.faculty_type == employee.faculty_type),
    )
    return db.scalars(stmt).all()


def ensure_employee_leave_balances(db: Session, employee: models.Employee):
    leave_types = employee_leave_types(db, employee)
    if not leave_types:
        return
    type_ids = [leave_type.id for leave_type in leave_types]
    existing_type_ids = set(db.scalars(select(models.HRLeaveBalance.leave_type_id).where(
        models.HRLeaveBalance.employee_id == employee.id,
        models.HRLeaveBalance.leave_type_id.in_(type_ids),
    )).all())
    for leave_type in leave_types:
        if leave_type.id not in existing_type_ids:
            db.add(models.HRLeaveBalance(
                institution_id=employee.institution_id,
                employee_id=employee.id,
                leave_type_id=leave_type.id,
                opening_balance=leave_type.annual_quota,
                credited=0,
                used=0,
            ))


def employees_for_leave_type(db: Session, leave_type: models.HRLeaveType):
    stmt = select(models.Employee)
    if leave_type.institution_id is not None:
        stmt = stmt.where(models.Employee.institution_id == leave_type.institution_id)
    if leave_type.faculty_type != "ALL":
        stmt = stmt.where(models.Employee.faculty_type == leave_type.faculty_type)
    return db.scalars(stmt).all()


@router.get("/api/hr/dashboard")
def hr_dashboard(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    scope_emp = models.Employee.institution_id == user.institution_id if user.institution_id else models.Employee.id > 0
    scope_att = models.HRAttendance.institution_id == user.institution_id if user.institution_id else models.HRAttendance.id > 0
    scope_leave = models.HRLeaveRequest.institution_id == user.institution_id if user.institution_id else models.HRLeaveRequest.id > 0
    return {
        "employees": db.scalar(select(func.count(models.Employee.id)).where(scope_emp, models.Employee.status == "Active")) or 0,
        "present_today": db.scalar(select(func.count(models.HRAttendance.id)).where(scope_att, models.HRAttendance.attendance_date == india_now().date(), func.lower(models.HRAttendance.status) == "present")) or 0,
        "pending_leave_requests": db.scalar(select(func.count(models.HRLeaveRequest.id)).where(scope_leave, models.HRLeaveRequest.status.in_(["Pending L1", "Pending L2"]))) or 0,
        "pending_od": db.scalar(select(func.count(models.HRODRequest.id)).where(models.HRODRequest.institution_id == user.institution_id if user.institution_id else models.HRODRequest.id > 0, models.HRODRequest.status == "Pending")) or 0,
        "pending_coff": db.scalar(select(func.count(models.HRCOffCredit.id)).where(models.HRCOffCredit.institution_id == user.institution_id if user.institution_id else models.HRCOffCredit.id > 0, models.HRCOffCredit.status == "Pending")) or 0
    }

@router.get("/api/hr/employees")
def hr_employees(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    stmt = select(models.Employee)
    if user.institution_id: stmt = stmt.where(models.Employee.institution_id == user.institution_id)
    output = []
    for employee in db.scalars(stmt.order_by(models.Employee.employee_no)).all():
        item = serialize(employee)
        institution = db.get(models.Institution, employee.institution_id) if employee.institution_id else None
        item["institution_name"] = institution.name if institution else "Unassigned institution"
        item["institution_code"] = institution.code if institution else None
        output.append(item)
    return output

@router.post("/api/hr/employees")
def hr_employee_create(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    if not payload.get("employee_no") or not payload.get("full_name"):
        raise HTTPException(422, "Employee code and full name are required")
    target_institution_id = user.institution_id or payload.get("institution_id")
    if not target_institution_id or not db.get(models.Institution, int(target_institution_id)):
        raise HTTPException(422, "Select a valid institution before creating an employee")
    if user.institution_id and int(target_institution_id) != user.institution_id:
        raise HTTPException(403, "You cannot create an employee under another institution")
    faculty_type = normalize_employee_faculty_type(payload.get("faculty_type"))
    obj = models.Employee(institution_id=int(target_institution_id),
        employee_no=payload["employee_no"], full_name=payload["full_name"],
        department=payload.get("department"), designation=payload.get("designation"),
        faculty_type=faculty_type, status=payload.get("status", "Active"))
    db.add(obj); db.flush()
    ensure_employee_leave_balances(db, obj)
    write_audit(db, user, "CREATE", "EMPLOYEE", obj.id, payload, obj.institution_id)
    try: db.commit(); db.refresh(obj)
    except IntegrityError: db.rollback(); raise HTTPException(409, "Employee code already exists or institution is invalid")
    return serialize(obj)

@router.patch("/api/hr/employees/{employee_id}")
def hr_employee_update(employee_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db); obj = db.get(models.Employee, employee_id)
    if not obj or (user.institution_id and obj.institution_id != user.institution_id): raise HTTPException(404, "Employee not found")
    changes = {k:v for k,v in payload.items() if k in {"employee_no","full_name","department","designation","status"}}
    if "faculty_type" in payload:
        changes["faculty_type"] = normalize_employee_faculty_type(payload["faculty_type"])
    for k,v in changes.items(): setattr(obj,k,v)
    if "faculty_type" in changes:
        ensure_employee_leave_balances(db, obj)
    write_audit(db,user,"UPDATE","EMPLOYEE",obj.id,changes,obj.institution_id); db.commit(); db.refresh(obj)
    return serialize(obj)

@router.get("/api/hr/attendance")
def hr_attendance(attendance_date: date | None = None, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    attendance_date = attendance_date or india_now().date()
    stmt = select(models.Employee)
    if user.institution_id: stmt = stmt.where(models.Employee.institution_id == user.institution_id)
    employees = db.scalars(stmt.order_by(models.Employee.employee_no)).all()
    a = select(models.HRAttendance).where(models.HRAttendance.attendance_date == attendance_date)
    if user.institution_id: a = a.where(models.HRAttendance.institution_id == user.institution_id)
    records = {x.employee_id:x for x in db.scalars(a).all()}
    od_stmt = select(models.HRODRequest.employee_id).where(
        models.HRODRequest.od_date == attendance_date,
        models.HRODRequest.status == "Approved",
    )
    if user.institution_id:
        od_stmt = od_stmt.where(models.HRODRequest.institution_id == user.institution_id)
    approved_od_employee_ids = set(db.scalars(od_stmt).all())
    output = []
    for employee in employees:
        record = records.get(employee.id)
        institution = db.get(models.Institution, employee.institution_id) if employee.institution_id else None
        minutes = None
        if record and record.in_time and record.out_time:
            try:
                minutes = attendance_working_minutes(record.in_time, record.out_time)
            except ValueError:
                minutes = None
        output.append({"employee_id": employee.id, "employee_no": employee.employee_no,
            "full_name": employee.full_name, "department": employee.department,
            "institution_id": employee.institution_id,
            "institution_name": institution.name if institution else "Unassigned institution",
            "in_time": record.in_time if record else None,
            "out_time": record.out_time if record else None,
            "working_minutes": minutes,
            "status": (
                "On Duty" if employee.id in approved_od_employee_ids
                else record.status if record else "Not Marked"
            ),
            "od_approved": employee.id in approved_od_employee_ids,
            "attendance_id": record.id if record else None})
    return output

@router.post("/api/hr/attendance/punch-in")
def hr_punch_in(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    employee = db.get(models.Employee, int(payload.get("employee_id", 0)))
    if not employee or (user.institution_id and employee.institution_id != user.institution_id):
        raise HTTPException(404, "Employee not found")
    if employee.status != "Active":
        raise HTTPException(409, "Only active employees can punch in")
    now = india_now()
    record = db.scalar(select(models.HRAttendance).where(
        models.HRAttendance.employee_id == employee.id,
        models.HRAttendance.attendance_date == now.date()))
    if record and record.in_time:
        raise HTTPException(409, "This employee has already punched in today")
    if not record:
        record = models.HRAttendance(institution_id=employee.institution_id,
            employee_id=employee.id, attendance_date=now.date())
        db.add(record)
    record.in_time = now.strftime("%H:%M:%S")
    record.out_time = None
    record.status = "On Duty" if has_approved_od(db, employee.id, now.date()) else "Working"
    record.source = "Punch"
    record.marked_by = user.id
    db.flush()
    write_audit(db, user, "PUNCH_IN", "HR_ATTENDANCE", record.id,
        {"employee_id": employee.id, "in_time": record.in_time}, employee.institution_id)
    db.commit(); db.refresh(record)
    return serialize(record)

@router.post("/api/hr/attendance/punch-out")
def hr_punch_out(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    employee = db.get(models.Employee, int(payload.get("employee_id", 0)))
    if not employee or (user.institution_id and employee.institution_id != user.institution_id):
        raise HTTPException(404, "Employee not found")
    now = india_now()
    record = db.scalar(select(models.HRAttendance).where(
        models.HRAttendance.employee_id == employee.id,
        models.HRAttendance.attendance_date == now.date()))
    if not record or not record.in_time:
        raise HTTPException(409, "Punch in must be recorded before punch out")
    if record.out_time:
        raise HTTPException(409, "This employee has already punched out today")
    record.out_time = now.strftime("%H:%M:%S")
    try:
        working_minutes = attendance_working_minutes(record.in_time, record.out_time)
    except ValueError:
        raise HTTPException(409, "The stored punch-in time is invalid; correct the attendance record before punching out.")
    record.status = (
        "On Duty" if has_approved_od(db, employee.id, now.date())
        else attendance_status_for_minutes(working_minutes)
    )
    record.source = "Punch"
    record.marked_by = user.id
    db.flush()
    write_audit(db, user, "PUNCH_OUT", "HR_ATTENDANCE", record.id,
        {"employee_id": employee.id, "out_time": record.out_time}, employee.institution_id)
    db.commit(); db.refresh(record)
    return serialize(record)

@router.post("/api/hr/attendance/mark")
def hr_mark_attendance(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    emp = db.get(models.Employee, int(payload.get("employee_id", 0)))
    if not emp or (user.institution_id and emp.institution_id != user.institution_id): raise HTTPException(404, "Employee not found")
    day = date.fromisoformat(payload.get("attendance_date", date.today().isoformat()))
    state = payload.get("status")
    if state not in {"Present","Absent","Half Day","On Duty"}: raise HTTPException(422, "Invalid attendance status")
    rec = db.scalar(select(models.HRAttendance).where(models.HRAttendance.employee_id==emp.id, models.HRAttendance.attendance_date==day))
    if not rec:
        rec = models.HRAttendance(institution_id=emp.institution_id, employee_id=emp.id, attendance_date=day); db.add(rec)
    if has_approved_od(db, emp.id, day) and state != "On Duty":
        raise HTTPException(409, "An approved OD request requires this date to remain On Duty.")
    rec.in_time=payload.get("in_time") or rec.in_time
    rec.out_time=payload.get("out_time") or rec.out_time
    if state == "Present":
        if not rec.in_time or not rec.out_time:
            raise HTTPException(422, "Present requires completed punch-in and punch-out times totaling at least 8 hours.")
        try:
            working_minutes = attendance_working_minutes(rec.in_time, rec.out_time)
        except ValueError:
            raise HTTPException(422, "Enter valid punch-in and punch-out times.")
        if working_minutes < 480:
            raise HTTPException(422, "Present requires at least 8 completed working hours.")
    elif state == "Half Day" and rec.in_time and rec.out_time:
        try:
            working_minutes = attendance_working_minutes(rec.in_time, rec.out_time)
        except ValueError:
            raise HTTPException(422, "Enter valid punch-in and punch-out times.")
        if working_minutes < 240:
            raise HTTPException(422, "Under 4 working hours must be marked Absent.")
    rec.status=state; rec.marked_by=user.id
    db.flush(); write_audit(db,user,"ATTENDANCE_MARK","HR_ATTENDANCE",rec.id,{"employee_id":emp.id,"date":day.isoformat(),"status":state},emp.institution_id)
    db.commit(); db.refresh(rec); return serialize(rec)

@router.get("/api/hr/leave-requests")
def hr_leave_list(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db); stmt=select(models.HRLeaveRequest)
    if user.institution_id: stmt=stmt.where(models.HRLeaveRequest.institution_id==user.institution_id)
    result=[]
    for r in db.scalars(stmt.order_by(models.HRLeaveRequest.created_at.desc())).all():
        e=db.get(models.Employee,r.employee_id); lt=db.get(models.HRLeaveType,r.leave_type_id) if r.leave_type_id else None
        d=serialize(r); d.update({"employee_name":e.full_name if e else "—","employee_no":e.employee_no if e else "—","leave_type":lt.name if lt else "Leave"})
        result.append(d)
    return result

@router.post("/api/hr/leave-requests")
def hr_leave_create(payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db); emp=db.get(models.Employee,int(payload.get("employee_id",0)))
    if not emp or (user.institution_id and emp.institution_id!=user.institution_id): raise HTTPException(404,"Employee not found")
    start=date.fromisoformat(payload["start_date"]); end=date.fromisoformat(payload["end_date"])
    if end < start: raise HTTPException(422,"End date cannot precede start date")
    obj=models.HRLeaveRequest(institution_id=emp.institution_id,employee_id=emp.id,leave_type_id=payload.get("leave_type_id"),
        start_date=start,end_date=end,days=float(payload.get("days",(end-start).days+1)),reason=payload.get("reason"),status="Pending L1")
    db.add(obj); db.flush(); write_audit(db,user,"LEAVE_APPLY","HR_LEAVE",obj.id,{"employee_id":emp.id},emp.institution_id)
    db.commit(); db.refresh(obj); return serialize(obj)

@router.post("/api/hr/leave-requests/{request_id}/decision")
def hr_leave_decision(request_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db)
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if role and role.key == "HR_ADMIN":
        raise HTTPException(403, "Leave approvals are handled by HOD (Level 1) and Principal (Level 2).")
    obj=db.get(models.HRLeaveRequest,request_id)
    if not obj or (user.institution_id and obj.institution_id!=user.institution_id): raise HTTPException(404,"Leave request not found")
    decision=payload.get("decision"); level=payload.get("level")
    if decision not in {"Approve","Reject"}: raise HTTPException(422,"Decision must be Approve or Reject")
    if level==1 and obj.status=="Pending L1":
        obj.level1_by=user.id; obj.level1_at=datetime.utcnow(); obj.status="Pending L2" if decision=="Approve" else "Rejected"
    elif level==2 and obj.status=="Pending L2":
        obj.level2_by=user.id; obj.level2_at=datetime.utcnow(); obj.status="Approved" if decision=="Approve" else "Rejected"
    else: raise HTTPException(409,"Approval level is not currently available")
    write_audit(db,user,"LEAVE_"+decision.upper(),"HR_LEAVE",obj.id,{"level":level,"status":obj.status},obj.institution_id)
    db.commit(); db.refresh(obj); return serialize(obj)


@router.get("/api/hr/leave-settings")
def hr_leave_settings(user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    role_key = require_hr(user, db)
    stmt = select(models.HRLeaveType).where(models.HRLeaveType.is_active.is_(True))
    if role_key == "HR_ADMIN" and user.institution_id:
        stmt = stmt.where(models.HRLeaveType.institution_id == user.institution_id)
    result = []
    for leave_type in db.scalars(stmt.order_by(models.HRLeaveType.institution_id, models.HRLeaveType.name)).all():
        institution = db.get(models.Institution, leave_type.institution_id) if leave_type.institution_id else None
        eligible_stmt = select(func.count(models.Employee.id))
        if leave_type.institution_id is not None:
            eligible_stmt = eligible_stmt.where(
                models.Employee.institution_id == leave_type.institution_id)
        if leave_type.faculty_type != "ALL":
            eligible_stmt = eligible_stmt.where(
                models.Employee.faculty_type == leave_type.faculty_type)
        eligible_count = db.scalar(eligible_stmt) or 0
        item = serialize(leave_type)
        item["institution_name"] = institution.name if institution else "All institutions"
        item["eligible_count"] = eligible_count
        result.append(item)
    return result


@router.post("/api/hr/leave-settings")
def hr_leave_settings_create(payload: dict,
                             user: models.User = Depends(get_current_user),
                             db: Session = Depends(get_db)):
    role_key = require_hr(user, db)
    name = str(payload.get("name", "")).strip()
    if not name or len(name) > 80:
        raise HTTPException(422, "Leave name is required and must be 80 characters or fewer")
    try:
        quota = float(payload["annual_quota"])
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "Annual quota must be a non-negative number")
    if not math.isfinite(quota) or quota < 0:
        raise HTTPException(422, "Annual quota must be a non-negative number")
    faculty_type = normalize_leave_faculty_type(payload.get("faculty_type"))

    raw_institution_id = (
        user.institution_id if role_key == "HR_ADMIN" and user.institution_id
        else payload.get("institution_id")
    )
    try:
        institution_id = int(raw_institution_id) if raw_institution_id not in (None, "") else None
    except (TypeError, ValueError):
        raise HTTPException(422, "Select a valid institution")
    if institution_id is not None and not db.get(models.Institution, institution_id):
        raise HTTPException(422, "Select a valid institution")
    if role_key == "HR_ADMIN" and user.institution_id and institution_id != user.institution_id:
        raise HTTPException(403, "You cannot add a leave type under another institution")

    duplicate_stmt = select(models.HRLeaveType.id).where(
        func.lower(models.HRLeaveType.name) == name.lower(),
        models.HRLeaveType.faculty_type == faculty_type,
        models.HRLeaveType.is_active.is_(True),
    )
    duplicate_stmt = duplicate_stmt.where(
        models.HRLeaveType.institution_id == institution_id
        if institution_id is not None
        else models.HRLeaveType.institution_id.is_(None)
    )
    if db.scalar(duplicate_stmt):
        raise HTTPException(409, "A leave type with this name and faculty type already exists")

    is_paid = payload.get("is_paid", True)
    if not isinstance(is_paid, bool):
        raise HTTPException(422, "Paid leave setting must be true or false")
    leave_type = models.HRLeaveType(
        institution_id=institution_id,
        name=name,
        faculty_type=faculty_type,
        annual_quota=quota,
        is_paid=is_paid,
        is_active=True,
    )
    db.add(leave_type)
    db.flush()
    employees = employees_for_leave_type(db, leave_type)
    for employee in employees:
        db.add(models.HRLeaveBalance(
            institution_id=employee.institution_id,
            employee_id=employee.id,
            leave_type_id=leave_type.id,
            opening_balance=quota,
            credited=0,
            used=0,
        ))
    write_audit(
        db, user, "CREATE", "HR_LEAVE_TYPE", leave_type.id,
        {"name": name, "annual_quota": quota, "faculty_type": faculty_type,
         "employee_balances_created": len(employees)},
        institution_id,
    )
    db.commit()
    db.refresh(leave_type)
    result = serialize(leave_type)
    result["employee_balances_updated"] = len(employees)
    return result


@router.patch("/api/hr/leave-settings/{leave_type_id}")
def hr_leave_settings_update(leave_type_id: int, payload: dict,
                             user: models.User = Depends(get_current_user),
                             db: Session = Depends(get_db)):
    role_key = require_hr(user, db)
    leave_type = db.get(models.HRLeaveType, leave_type_id)
    if not leave_type or not leave_type.is_active or (role_key == "HR_ADMIN" and user.institution_id
                          and leave_type.institution_id != user.institution_id):
        raise HTTPException(404, "Leave type not found")
    name = str(payload.get("name", leave_type.name) or "").strip()
    if not name or len(name) > 80:
        raise HTTPException(422, "Leave name is required and must be 80 characters or fewer")
    try:
        quota = float(payload.get("annual_quota", leave_type.annual_quota))
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "Annual quota must be a non-negative number")
    if not math.isfinite(quota) or quota < 0:
        raise HTTPException(422, "Annual quota must be a non-negative number")
    faculty_type = normalize_leave_faculty_type(
        payload.get("faculty_type", leave_type.faculty_type))
    is_paid = payload.get("is_paid", leave_type.is_paid)
    if not isinstance(is_paid, bool):
        raise HTTPException(422, "Paid leave setting must be true or false")

    duplicate_stmt = select(models.HRLeaveType.id).where(
        func.lower(models.HRLeaveType.name) == name.lower(),
        models.HRLeaveType.faculty_type == faculty_type,
        models.HRLeaveType.id != leave_type.id,
        models.HRLeaveType.is_active.is_(True),
    )
    duplicate_stmt = duplicate_stmt.where(
        models.HRLeaveType.institution_id == leave_type.institution_id
        if leave_type.institution_id is not None
        else models.HRLeaveType.institution_id.is_(None)
    )
    if db.scalar(duplicate_stmt):
        raise HTTPException(409, "A leave type with this name and faculty type already exists")

    old_name = leave_type.name
    old_quota = leave_type.annual_quota
    old_faculty_type = leave_type.faculty_type
    old_is_paid = leave_type.is_paid
    leave_type.name = name
    leave_type.annual_quota = quota
    leave_type.faculty_type = faculty_type
    leave_type.is_paid = is_paid
    employees = employees_for_leave_type(db, leave_type)
    employee_ids = [employee.id for employee in employees]
    balances = db.scalars(select(models.HRLeaveBalance).where(
        models.HRLeaveBalance.leave_type_id == leave_type.id,
        models.HRLeaveBalance.employee_id.in_(employee_ids),
    )).all() if employee_ids else []
    balances_by_employee = {balance.employee_id: balance for balance in balances}
    for employee in employees:
        balance = balances_by_employee.get(employee.id)
        if balance:
            balance.opening_balance = quota
        else:
            db.add(models.HRLeaveBalance(
                institution_id=employee.institution_id,
                employee_id=employee.id,
                leave_type_id=leave_type.id,
                opening_balance=quota,
                credited=0,
                used=0,
            ))

    write_audit(
        db, user, "UPDATE", "HR_LEAVE_TYPE", leave_type.id,
        {"name": {"old": old_name, "new": name},
         "annual_quota": {"old": old_quota, "new": quota},
         "faculty_type": {"old": old_faculty_type, "new": faculty_type},
         "is_paid": {"old": old_is_paid, "new": is_paid},
         "employee_balances_updated": len(employees)},
        leave_type.institution_id,
    )
    db.commit()
    db.refresh(leave_type)
    result = serialize(leave_type)
    result["employee_balances_updated"] = len(employees)
    return result


@router.delete("/api/hr/leave-settings/{leave_type_id}")
def hr_leave_settings_delete(leave_type_id: int,
                             user: models.User = Depends(get_current_user),
                             db: Session = Depends(get_db)):
    role_key = require_hr(user, db)
    leave_type = db.get(models.HRLeaveType, leave_type_id)
    if (not leave_type or not leave_type.is_active
            or (role_key == "HR_ADMIN" and user.institution_id
                and leave_type.institution_id != user.institution_id)):
        raise HTTPException(404, "Leave type not found")
    leave_type.is_active = False
    write_audit(
        db, user, "DELETE", "HR_LEAVE_TYPE", leave_type.id,
        {"name": leave_type.name, "soft_deleted": True},
        leave_type.institution_id,
    )
    db.commit()
    return {"id": leave_type.id, "deleted": True}


@router.get("/api/hr/leave-balances")
def hr_leave_balances(search: str = Query(..., min_length=2, max_length=100),
                      user: models.User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    role_key = require_hr(user, db)
    search = search.strip()
    if len(search) < 2:
        raise HTTPException(422, "Enter at least two characters to search employees")
    employee_stmt = select(models.Employee).where(or_(
        models.Employee.employee_no.ilike(f"%{search}%"),
        models.Employee.full_name.ilike(f"%{search}%"),
    ))
    if role_key == "HR_ADMIN" and user.institution_id:
        employee_stmt = employee_stmt.where(
            models.Employee.institution_id == user.institution_id)
    employees = db.scalars(employee_stmt.order_by(
        models.Employee.full_name, models.Employee.employee_no).limit(50)).all()
    if not employees:
        return []

    employee_ids = [employee.id for employee in employees]
    institution_ids = {employee.institution_id for employee in employees
                       if employee.institution_id is not None}
    leave_type_stmt = select(models.HRLeaveType).where(
        models.HRLeaveType.is_active.is_(True))
    if institution_ids:
        leave_type_stmt = leave_type_stmt.where(or_(
            models.HRLeaveType.institution_id.in_(institution_ids),
            models.HRLeaveType.institution_id.is_(None),
        ))
    leave_types = db.scalars(leave_type_stmt.order_by(models.HRLeaveType.name)).all()
    leave_type_ids = [leave_type.id for leave_type in leave_types]
    balances = db.scalars(select(models.HRLeaveBalance).where(
        models.HRLeaveBalance.employee_id.in_(employee_ids),
        models.HRLeaveBalance.leave_type_id.in_(leave_type_ids),
    )).all() if leave_type_ids else []
    balance_map = {(balance.employee_id, balance.leave_type_id): balance
                   for balance in balances}
    institutions = {
        institution.id: institution.name
        for institution in db.scalars(select(models.Institution).where(
            models.Institution.id.in_(institution_ids))).all()
    } if institution_ids else {}

    result = []
    for employee in employees:
        for leave_type in leave_types:
            if leave_type.institution_id not in {None, employee.institution_id}:
                continue
            if leave_type.faculty_type not in {"ALL", employee.faculty_type}:
                continue
            balance = balance_map.get((employee.id, leave_type.id))
            opening = balance.opening_balance if balance else 0
            credited = balance.credited if balance else 0
            used = balance.used if balance else 0
            result.append({
                "employee_id": employee.id,
                "employee_no": employee.employee_no,
                "employee_name": employee.full_name,
                "institution_id": employee.institution_id,
                "institution_name": institutions.get(employee.institution_id, "Unassigned institution"),
                "employee_faculty_type": employee.faculty_type,
                "leave_type_id": leave_type.id,
                "leave_type": leave_type.name,
                "annual_quota": leave_type.annual_quota,
                "opening_balance": opening,
                "credited": credited,
                "used": used,
                "available": max(opening + credited - used, 0),
            })
    return result


@router.patch("/api/hr/leave-balances/{employee_id}/{leave_type_id}")
def hr_leave_balance_update(employee_id: int, leave_type_id: int, payload: dict,
                            user: models.User = Depends(get_current_user),
                            db: Session = Depends(get_db)):
    role_key = require_hr(user, db)
    employee = db.get(models.Employee, employee_id)
    leave_type = db.get(models.HRLeaveType, leave_type_id)
    if (not employee or not leave_type
            or (role_key == "HR_ADMIN" and user.institution_id
                and employee.institution_id != user.institution_id)
            or leave_type.institution_id not in {None, employee.institution_id}
            or leave_type.faculty_type not in {"ALL", employee.faculty_type}
            or not leave_type.is_active):
        raise HTTPException(404, "Employee leave balance not found")
    try:
        opening = float(payload["opening_balance"])
        credited = float(payload.get("credited", 0))
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "Entitlement and credited days must be non-negative numbers")
    if not math.isfinite(opening) or not math.isfinite(credited) or opening < 0 or credited < 0:
        raise HTTPException(422, "Entitlement and credited days must be non-negative numbers")

    balance = db.scalar(select(models.HRLeaveBalance).where(
        models.HRLeaveBalance.employee_id == employee.id,
        models.HRLeaveBalance.leave_type_id == leave_type.id))
    old_values = {
        "opening_balance": balance.opening_balance if balance else 0,
        "credited": balance.credited if balance else 0,
    }
    if not balance:
        balance = models.HRLeaveBalance(
            institution_id=employee.institution_id,
            employee_id=employee.id,
            leave_type_id=leave_type.id,
            opening_balance=opening,
            credited=credited,
            used=0,
        )
        db.add(balance)
    else:
        balance.opening_balance = opening
        balance.credited = credited
    db.flush()
    write_audit(
        db, user, "UPDATE", "HR_LEAVE_BALANCE", balance.id,
        {"employee_id": employee.id, "leave_type_id": leave_type.id,
         "old": old_values, "new": {"opening_balance": opening, "credited": credited}},
        employee.institution_id,
    )
    db.commit()
    db.refresh(balance)
    return serialize(balance)


HR_RESOURCES = {
 "od-requests": (models.HRODRequest, ["employee_id","od_date","location","purpose","status"]),
 "coff-credits": (models.HRCOffCredit, ["employee_id","earned_date","days","reason","status"]),
 "coff-utilisation": (models.HRCOffUtilisation, ["employee_id","utilisation_date","days","status","reason"]),
 "appraisals": (models.HRAppraisal, ["employee_id","period","self_rating","hod_rating","principal_rating","hr_rating","status"])
}
@router.get("/api/hr/{resource}")
def hr_resource_list(resource: str, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user,db)
    if resource not in HR_RESOURCES: raise HTTPException(404,"Unknown HR resource")
    model, fields=HR_RESOURCES[resource]; stmt=select(model)
    if user.institution_id: stmt=stmt.where(model.institution_id==user.institution_id)
    return [serialize(x) for x in db.scalars(stmt.order_by(model.id.desc())).all()]

@router.post("/api/hr/{resource}")
def hr_resource_create(resource: str, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user,db)
    if resource not in HR_RESOURCES: raise HTTPException(404,"Unknown HR resource")
    model, fields=HR_RESOURCES[resource]
    data={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    if resource == "appraisals" and data.get("self_rating") is not None and not data.get("status"):
        data["status"] = "Pending HOD"
    if resource in {"od-requests", "coff-credits", "coff-utilisation"}:
        data["status"] = "Pending L1"
    if "institution_id" in model.__table__.columns: data["institution_id"]=user.institution_id or payload.get("institution_id")
    obj=model(**data); db.add(obj)
    try:
        db.flush(); write_audit(db,user,"CREATE",resource.upper(),obj.id,data,user.institution_id); db.commit(); db.refresh(obj)
    except IntegrityError: db.rollback(); raise HTTPException(409,"Invalid HR record or linked employee")
    return serialize(obj)

@router.patch("/api/hr/{resource}/{record_id}")
def hr_resource_update(resource: str, record_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user,db)
    if resource not in HR_RESOURCES: raise HTTPException(404,"Unknown HR resource")
    if resource in {"od-requests", "coff-credits", "coff-utilisation"} and "status" in payload:
        raise HTTPException(403,"OD and C-Off approvals are handled by HOD (Level 1) and Principal (Level 2).")
    model, fields=HR_RESOURCES[resource]; obj=db.get(model,record_id)
    if not obj or (user.institution_id and getattr(obj,"institution_id",user.institution_id)!=user.institution_id): raise HTTPException(404,"Record not found")
    changes={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    for k,v in changes.items(): setattr(obj,k,v)
    write_audit(db,user,"UPDATE",resource.upper(),obj.id,changes,user.institution_id); db.commit(); db.refresh(obj); return serialize(obj)

@router.post("/api/hr/od-requests/{record_id}/decision")
def hr_od_decision(record_id: int,payload: dict,user: models.User=Depends(get_current_user),db: Session=Depends(get_db)):
    require_hr(user,db)
    raise HTTPException(403, "OD approvals are handled by HOD (Level 1) and Principal (Level 2).")

@router.post("/api/hr/coff-credits/{record_id}/decision")
def hr_coff_decision(record_id: int,payload: dict,user: models.User=Depends(get_current_user),db: Session=Depends(get_db)):
    require_hr(user,db)
    raise HTTPException(403, "C-Off approvals are handled by HOD (Level 1) and Principal (Level 2).")




@router.post("/api/hr/appraisals/{appraisal_id}/final-decision")
def hr_appraisal_final_decision(appraisal_id: int, payload: dict,
                                user: models.User = Depends(get_current_user),
                                db: Session = Depends(get_db)):
    require_hr(user, db)
    appraisal = db.get(models.HRAppraisal, appraisal_id)
    if not appraisal or (user.institution_id and appraisal.institution_id != user.institution_id):
        raise HTTPException(404, "Appraisal record not found")
    if appraisal.status != "Pending HR":
        raise HTTPException(409, "Appraisal is not awaiting HR review")
    decision = payload.get("decision")
    if decision not in {"Approve", "Reject"}:
        raise HTTPException(422, "Decision must be Approve or Reject")
    rating = None
    if decision == "Approve":
        try:
            rating = float(payload.get("rating"))
        except (TypeError, ValueError):
            raise HTTPException(422, "An HR rating from 1 to 5 is required")
        if not 1 <= rating <= 5:
            raise HTTPException(422, "Rating must be between 1 and 5")
        appraisal.hr_rating = rating
        appraisal.status = "Final Approved"
    else:
        appraisal.status = "Rejected"
    write_audit(db, user, "APPRAISAL_HR_" + decision.upper(), "HR_APPRAISAL",
                appraisal.id, {"hr_rating": rating, "status": appraisal.status},
                appraisal.institution_id)
    db.commit()
    db.refresh(appraisal)
    return serialize(appraisal)

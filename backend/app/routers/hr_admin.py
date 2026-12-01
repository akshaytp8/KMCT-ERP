"""HR Admin APIs: employees, attendance, leave approvals, OD, C-Off and appraisal."""
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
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

# HR Admin endpoints
def require_hr(user: models.User, db: Session):
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if not role or role.key not in {"HR_ADMIN", "SUPERADMIN"}:
        raise HTTPException(403, "HR Admin access required")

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
    obj = models.Employee(institution_id=int(target_institution_id),
        employee_no=payload["employee_no"], full_name=payload["full_name"],
        department=payload.get("department"), designation=payload.get("designation"),
        status=payload.get("status", "Active"))
    db.add(obj); db.flush()
    write_audit(db, user, "CREATE", "EMPLOYEE", obj.id, payload, obj.institution_id)
    try: db.commit(); db.refresh(obj)
    except IntegrityError: db.rollback(); raise HTTPException(409, "Employee code already exists or institution is invalid")
    return serialize(obj)

@router.patch("/api/hr/employees/{employee_id}")
def hr_employee_update(employee_id: int, payload: dict, user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    require_hr(user, db); obj = db.get(models.Employee, employee_id)
    if not obj or (user.institution_id and obj.institution_id != user.institution_id): raise HTTPException(404, "Employee not found")
    changes = {k:v for k,v in payload.items() if k in {"employee_no","full_name","department","designation","status"}}
    for k,v in changes.items(): setattr(obj,k,v)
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
    output = []
    for employee in employees:
        record = records.get(employee.id)
        institution = db.get(models.Institution, employee.institution_id) if employee.institution_id else None
        minutes = None
        if record and record.in_time and record.out_time:
            try:
                def parse_clock(value):
                    for clock_format in ("%H:%M:%S", "%H:%M"):
                        try:
                            return datetime.strptime(value, clock_format)
                        except ValueError:
                            pass
                    raise ValueError("Unsupported attendance time format")
                start = parse_clock(record.in_time)
                finish = parse_clock(record.out_time)
                minutes = max(int((finish - start).total_seconds() // 60), 0)
            except ValueError:
                minutes = None
        output.append({"employee_id": employee.id, "employee_no": employee.employee_no,
            "full_name": employee.full_name, "department": employee.department,
            "institution_id": employee.institution_id,
            "institution_name": institution.name if institution else "Unassigned institution",
            "in_time": record.in_time if record else None,
            "out_time": record.out_time if record else None,
            "working_minutes": minutes,
            "status": record.status if record else "Not Marked",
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
    record.status = "Present"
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
    record.status = "Present"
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
    rec.status=state; rec.in_time=payload.get("in_time") or rec.in_time; rec.out_time=payload.get("out_time") or rec.out_time; rec.marked_by=user.id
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

HR_RESOURCES = {
 "leave-types": (models.HRLeaveType, ["name","annual_quota","is_paid","is_active"]),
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
    model, fields=HR_RESOURCES[resource]; obj=db.get(model,record_id)
    if not obj or (user.institution_id and getattr(obj,"institution_id",user.institution_id)!=user.institution_id): raise HTTPException(404,"Record not found")
    changes={k:parse_value(model,k,v) for k,v in payload.items() if k in fields}
    for k,v in changes.items(): setattr(obj,k,v)
    write_audit(db,user,"UPDATE",resource.upper(),obj.id,changes,user.institution_id); db.commit(); db.refresh(obj); return serialize(obj)

@router.post("/api/hr/od-requests/{record_id}/decision")
def hr_od_decision(record_id: int,payload: dict,user: models.User=Depends(get_current_user),db: Session=Depends(get_db)):
    require_hr(user,db)
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if role and role.key == "HR_ADMIN":
        raise HTTPException(403, "OD approvals are handled by HOD (Level 1) and Principal (Level 2).")
    obj=db.get(models.HRODRequest,record_id)
    if not obj or (user.institution_id and obj.institution_id!=user.institution_id): raise HTTPException(404,"OD request not found")
    if obj.status!="Pending": raise HTTPException(409,"Request already processed")
    obj.status="Approved" if payload.get("decision")=="Approve" else "Rejected"; obj.approved_by=user.id
    write_audit(db,user,"OD_"+obj.status.upper(),"HR_OD",obj.id,{},obj.institution_id); db.commit(); db.refresh(obj); return serialize(obj)

@router.post("/api/hr/coff-credits/{record_id}/decision")
def hr_coff_decision(record_id: int,payload: dict,user: models.User=Depends(get_current_user),db: Session=Depends(get_db)):
    require_hr(user,db)
    role = db.get(models.Role, user.role_id) if user.role_id else None
    if role and role.key == "HR_ADMIN":
        raise HTTPException(403, "C-Off approvals are handled by HOD (Level 1) and Principal (Level 2).")
    obj=db.get(models.HRCOffCredit,record_id)
    if not obj or (user.institution_id and obj.institution_id!=user.institution_id): raise HTTPException(404,"C-Off request not found")
    if obj.status!="Pending": raise HTTPException(409,"Request already processed")
    obj.status="Approved" if payload.get("decision")=="Approve" else "Rejected"; obj.approved_by=user.id
    write_audit(db,user,"COFF_"+obj.status.upper(),"HR_COFF",obj.id,{},obj.institution_id); db.commit(); db.refresh(obj); return serialize(obj)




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

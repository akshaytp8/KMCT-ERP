import os
from datetime import date
from sqlalchemy import select
from .models import (Institution, Role, Permission, RolePermission, User, Employee, FacultyProfile, FacultyClass, FacultyClassStudent, Student, HRLeaveType, HRLeaveBalance, AcademicCalendarEvent, FacultyNotice, StudentPortalProfile)
from .security import hash_password

DEFAULT_ROLES = [
    ("SUPERADMIN", "Super Admin", "Central administration across institutions"),
    ("FINANCE_ADMIN", "Finance Admin", "Fee configuration and financial operations"),
    ("HR_ADMIN", "HR Admin", "Employee and HR operations"),
    ("ADMIN", "Admin", "Student administration and academic operations"),
    ("FACULTY", "Faculty", "Teaching and classroom activities"),
    ("HOD", "HOD", "Department-level review and approvals"),
    ("PRINCIPAL", "Principal", "Institution-level approvals"),
    ("STUDENT", "Student", "Student self-service portal"),
]

DEFAULT_PERMISSIONS = [
    ("dashboard.view", "View dashboard", "Dashboard"),
    ("institutions.manage", "Manage institutions", "Institution Setup"),
    ("masters.manage", "Manage academic masters", "Institution Setup"),
    ("users.manage", "Manage users", "Access Control"),
    ("roles.manage", "Manage roles", "Access Control"),
    ("permissions.manage", "Manage permissions", "Access Control"),
    ("workflows.manage", "Manage approval workflows", "Workflow"),
    ("notifications.manage", "Manage notifications", "Communication"),
    ("audit.view", "View audit logs", "Monitoring"),
    ("reports.view", "View institution reports", "Reports"),
    ("finance.dashboard.view", "View finance dashboard", "Finance"),
    ("finance.fees.manage", "Manage fee structures and heads", "Finance"),
    ("finance.ledger.manage", "Manage student fee mapping and ledger", "Finance"),
    ("finance.payments.view", "View payment collections", "Finance"),
    ("finance.reports.view", "View finance reports", "Finance"),
    ("hr.dashboard.view", "View HR dashboard", "HR"),
    ("hr.employees.manage", "Manage employees", "HR"),
    ("hr.attendance.manage", "Manage attendance", "HR"),
    ("hr.leave.manage", "Manage leave and approvals", "HR"),
    ("hr.od.manage", "Manage On Duty requests", "HR"),
    ("hr.coff.manage", "Manage compensatory off", "HR"),
    ("hr.appraisal.manage", "Manage employee appraisal", "HR"),
    ("faculty.academic.view", "View assigned academic records", "Faculty"),
    ("faculty.attendance.manage", "Mark student attendance", "Faculty"),
    ("faculty.marks.manage", "Create assessments and upload marks", "Faculty"),
    ("faculty.resources.manage", "Manage lesson plans and learning resources", "Faculty"),
    ("faculty.leave.apply", "Apply for faculty leave and OD", "Faculty"),
    ("approvals.level1", "Review Level 1 requests", "Approvals"),
    ("approvals.level2", "Review Level 2 requests", "Approvals"),
    ("admin.students.manage", "Manage student admissions and records", "Admin"),
    ("admin.academics.manage", "Manage academic mappings and timetable", "Admin"),
    ("admin.documents.manage", "Manage student documents", "Admin"),
    ("admin.users.manage", "Manage institution user access", "Admin"),
    ("admin.reports.view", "View student and academic reports", "Admin"),
]

def seed_database(db):
    ncp = db.scalar(select(Institution).where(Institution.code == "NCP"))
    if not ncp:
        ncp = Institution(code="NCP", name="National College of Pharmacy", address="KMCT", is_active=True)
        db.add(ncp)
        db.flush()
    for key, name, description in DEFAULT_ROLES:
        if not db.scalar(select(Role).where(Role.key == key)):
            db.add(Role(key=key, name=name, description=description, is_system=True))
    for key, name, module in DEFAULT_PERMISSIONS:
        if not db.scalar(select(Permission).where(Permission.key == key)):
            db.add(Permission(key=key, name=name, module=module))
    db.flush()
    # Grant the seeded Super Admin every starter permission in the configuration matrix.
    super_role = db.scalar(select(Role).where(Role.key == "SUPERADMIN"))
    if super_role:
        for permission in db.scalars(select(Permission)).all():
            exists = db.scalar(select(RolePermission).where(
                RolePermission.role_id == super_role.id,
                RolePermission.permission_id == permission.id,
            ))
            if not exists:
                db.add(RolePermission(role_id=super_role.id, permission_id=permission.id, is_granted=True))
    finance_role = db.scalar(select(Role).where(Role.key == "FINANCE_ADMIN"))
    if finance_role:
        for permission in db.scalars(select(Permission).where(Permission.module == "Finance")).all():
            exists = db.scalar(select(RolePermission).where(RolePermission.role_id == finance_role.id, RolePermission.permission_id == permission.id))
            if not exists:
                db.add(RolePermission(role_id=finance_role.id, permission_id=permission.id, is_granted=True))
    hr_role = db.scalar(select(Role).where(Role.key == "HR_ADMIN"))
    if hr_role:
        for permission in db.scalars(select(Permission).where(Permission.module == "HR")).all():
            exists = db.scalar(select(RolePermission).where(RolePermission.role_id == hr_role.id, RolePermission.permission_id == permission.id))
            if not exists:
                db.add(RolePermission(role_id=hr_role.id, permission_id=permission.id, is_granted=True))

    admin_role = db.scalar(select(Role).where(Role.key == "ADMIN"))
    if admin_role:
        for permission in db.scalars(select(Permission).where(Permission.module == "Admin")).all():
            exists = db.scalar(select(RolePermission).where(RolePermission.role_id == admin_role.id, RolePermission.permission_id == permission.id))
            if not exists:
                db.add(RolePermission(role_id=admin_role.id, permission_id=permission.id, is_granted=True))
    # Academic roles receive only their relevant starter permissions.
    for role_key, modules in [
        ("FACULTY", {"Faculty"}),
        ("HOD", {"Faculty", "Approvals"}),
        ("PRINCIPAL", {"Approvals"}),
    ]:
        target_role = db.scalar(select(Role).where(Role.key == role_key))
        if target_role:
            for permission in db.scalars(select(Permission).where(Permission.module.in_(modules))).all():
                exists = db.scalar(select(RolePermission).where(
                    RolePermission.role_id == target_role.id,
                    RolePermission.permission_id == permission.id))
                if not exists:
                    db.add(RolePermission(role_id=target_role.id, permission_id=permission.id, is_granted=True))

    username = os.getenv("SUPERADMIN_USERNAME", "admin")
    email = os.getenv("SUPERADMIN_EMAIL", "admin@kmct.local")
    user = db.scalar(select(User).where(User.username == username))
    if not user:
        role = db.scalar(select(Role).where(Role.key == "SUPERADMIN"))
        password = os.getenv("SUPERADMIN_PASSWORD", "ChangeMe123!")
        user = User(username=username, full_name="KMCT Super Admin", email=email,
                    password_hash=hash_password(password), institution_id=None,
                    role_id=role.id if role else None, is_active=True)
        db.add(user)
    finance_username = os.getenv("FINANCE_USERNAME", "finance")
    finance_user = db.scalar(select(User).where(User.username == finance_username))
    if not finance_user:
        finance_role = db.scalar(select(Role).where(Role.key == "FINANCE_ADMIN"))
        finance_user = User(username=finance_username, full_name="Joseph Mathew", email=os.getenv("FINANCE_EMAIL", "finance@kmct.local"),
                            password_hash=hash_password(os.getenv("FINANCE_PASSWORD", "Finance123!")),
                            institution_id=ncp.id, role_id=finance_role.id if finance_role else None, is_active=True)
        db.add(finance_user)

    hr_username = os.getenv("HR_USERNAME", "hr")
    hr_user = db.scalar(select(User).where(User.username == hr_username))
    if not hr_user:
        hr_role = db.scalar(select(Role).where(Role.key == "HR_ADMIN"))
        hr_user = User(username=hr_username, full_name="Fathima K", email=os.getenv("HR_EMAIL", "hr@kmct.local"),
                       password_hash=hash_password(os.getenv("HR_PASSWORD", "HRAdmin123!")),
                       institution_id=ncp.id, role_id=hr_role.id if hr_role else None, is_active=True)
        db.add(hr_user)

    admin_username = os.getenv("ADMIN_USERNAME", "adminoffice")
    admin_user = db.scalar(select(User).where(User.username == admin_username))
    if not admin_user:
        admin_role = db.scalar(select(Role).where(Role.key == "ADMIN"))
        admin_user = User(username=admin_username, full_name="NCP Admin", email=os.getenv("ADMIN_EMAIL", "adminoffice@kmct.local"),
                          password_hash=hash_password(os.getenv("ADMIN_PASSWORD", "Admin123!")),
                          institution_id=ncp.id, role_id=admin_role.id if admin_role else None, is_active=True)
        db.add(admin_user)
    # Development demo accounts for the Faculty / HOD / Principal workflow.
    # In production, create named accounts through the approved user-management process.
    staff_accounts = [
        ("faculty", "Ms. Priya Nair", "faculty@kmct.local", "FACULTY", "E003", "Faculty", "Pharmacy"),
        ("hod", "Dr. Anitha Rao", "hod@kmct.local", "HOD", "E002", "HOD", "Pharmacy"),
        ("principal", "Dr. Suresh Menon", "principal@kmct.local", "PRINCIPAL", "E001", "Principal", "Administration"),
    ]
    linked_users = {}
    for username, full_name, email, role_key, employee_no, designation, department in staff_accounts:
        employee = db.scalar(select(Employee).where(Employee.employee_no == employee_no))
        if not employee:
            employee = Employee(institution_id=ncp.id, employee_no=employee_no, full_name=full_name,
                                department=department, designation=designation, status="Active")
            db.add(employee)
            db.flush()
        role = db.scalar(select(Role).where(Role.key == role_key))
        staff_user = db.scalar(select(User).where(User.username == username))
        if not staff_user:
            password_env = {"faculty": "FACULTY_PASSWORD", "hod": "HOD_PASSWORD", "principal": "PRINCIPAL_PASSWORD"}[username]
            default_password = {"faculty": "Faculty123!", "hod": "HOD123!", "principal": "Principal123!"}[username]
            staff_user = User(username=username, full_name=full_name, email=email,
                password_hash=hash_password(os.getenv(password_env, default_password)),
                institution_id=ncp.id, role_id=role.id if role else None, is_active=True)
            db.add(staff_user)
            db.flush()
        linked_users[username] = (staff_user, employee)

    faculty_user, faculty_employee = linked_users["faculty"]
    if not db.scalar(select(FacultyProfile).where(FacultyProfile.user_id == faculty_user.id)):
        db.add(FacultyProfile(user_id=faculty_user.id, employee_id=faculty_employee.id, institution_id=ncp.id))

    # Demo student records are intentionally minimal and belong to the NCP pilot institution.
    demo_students = [
        ("NCP2024001", "Aarav Menon", "B.Pharm", "2024"),
        ("NCP2024002", "Diya Nair", "B.Pharm", "2024"),
        ("NCP2024003", "Ishaan Thomas", "B.Pharm", "2024"),
        ("NCP2024004", "Maya Joseph", "B.Pharm", "2024"),
    ]
    student_rows = []
    for student_no, full_name, course, batch in demo_students:
        student = db.scalar(select(Student).where(Student.student_no == student_no))
        if not student:
            student = Student(institution_id=ncp.id, student_no=student_no, full_name=full_name,
                              course=course, batch=batch, status="Active")
            db.add(student)
            db.flush()
        student_rows.append(student)

    demo_classes = [
        ("Pharmacology – B.Pharm S3", "B.Pharm", "2024", "Semester 3", "Pharmacology", "Lab 2", "Monday", "09:00", "10:00"),
        ("Human Anatomy – B.Pharm S3", "B.Pharm", "2024", "Semester 3", "Human Anatomy", "Room 104", "Wednesday", "11:00", "12:00"),
    ]
    class_rows = []
    for title, course, batch, semester, subject, room, weekday, start_time, end_time in demo_classes:
        cls = db.scalar(select(FacultyClass).where(FacultyClass.title == title, FacultyClass.institution_id == ncp.id))
        if not cls:
            cls = FacultyClass(institution_id=ncp.id, faculty_user_id=faculty_user.id, title=title,
                course=course, batch=batch, semester=semester, subject=subject, room=room,
                weekday=weekday, start_time=start_time, end_time=end_time, is_active=True)
            db.add(cls)
            db.flush()
        class_rows.append(cls)
        for student in student_rows:
            if not db.scalar(select(FacultyClassStudent).where(
                FacultyClassStudent.class_id == cls.id, FacultyClassStudent.student_id == student.id)):
                db.add(FacultyClassStudent(class_id=cls.id, student_id=student.id))

    # Development student login linked to the first seeded student record.
    student_username = os.getenv("STUDENT_USERNAME", "student")
    student_user = db.scalar(select(User).where(User.username == student_username))
    if not student_user:
        student_role = db.scalar(select(Role).where(Role.key == "STUDENT"))
        student_user = User(username=student_username, full_name=student_rows[0].full_name,
            email=os.getenv("STUDENT_EMAIL", "student@kmct.local"),
            password_hash=hash_password(os.getenv("STUDENT_PASSWORD", "Student123!")),
            institution_id=ncp.id, role_id=student_role.id if student_role else None, is_active=True)
        db.add(student_user)
        db.flush()
    if not db.scalar(select(StudentPortalProfile).where(StudentPortalProfile.user_id == student_user.id)):
        db.add(StudentPortalProfile(user_id=student_user.id, student_id=student_rows[0].id, institution_id=ncp.id))

    # Seed leave types and a sample faculty balance for the screenshot's balance cards.
    leave_defaults = [("CL", 12), ("SL", 8), ("EL", 15)]
    for leave_name, quota in leave_defaults:
        leave_type = db.scalar(select(HRLeaveType).where(
            HRLeaveType.name == leave_name, HRLeaveType.institution_id == ncp.id))
        if not leave_type:
            leave_type = HRLeaveType(institution_id=ncp.id, name=leave_name, annual_quota=quota,
                                     is_paid=True, is_active=True)
            db.add(leave_type)
            db.flush()
        if not db.scalar(select(HRLeaveBalance).where(
            HRLeaveBalance.employee_id == faculty_employee.id, HRLeaveBalance.leave_type_id == leave_type.id)):
            db.add(HRLeaveBalance(institution_id=ncp.id, employee_id=faculty_employee.id,
                leave_type_id=leave_type.id, opening_balance=quota, credited=0, used=0))

    if not db.scalar(select(AcademicCalendarEvent).where(AcademicCalendarEvent.institution_id == ncp.id)):
        db.add(AcademicCalendarEvent(institution_id=ncp.id, title="Semester Classes Begin",
            event_type="Academic", start_date=date(2026, 11, 16),
            description="Sample academic calendar event for the pilot portal."))
    if not db.scalar(select(FacultyNotice).where(FacultyNotice.institution_id == ncp.id)):
        db.add(FacultyNotice(institution_id=ncp.id, title="Faculty Portal Pilot",
            message="Please review your timetable and update attendance after each class.",
            audience="Faculty", is_active=True))

    db.commit()

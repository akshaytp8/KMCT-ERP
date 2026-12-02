# Backend API routers

Each file owns the API endpoints for one portal:

- `super_admin.py` — `/api/admin/*`
- `finance_admin.py` — `/api/finance/*`
- `hr_admin.py` — `/api/hr/*`
- `auth.py` — shared `/api/auth/*`

All routers use shared SQLAlchemy models from `app/models.py`, the database session from `app/database.py`, and common authentication / audit helpers from `app/core/dependencies.py`.

The HR router provides leave type creation and policy quotas by faculty type, employee classification, and searchable individual balance updates for HR Admin and Super Admin.

When adding an endpoint, add it to the matching role router and keep the existing `/api/...` route naming convention.

## Faculty / HOD / Principal

`faculty.py` contains `/api/faculty/*` endpoints for classes, students, student attendance, internal assessments, lesson plans, calendar, LMS records, feedback, notices, leave balances and faculty requests. HOD and Principal approval APIs implement Level 1 and Level 2 request handling. OD approval records the date as On Duty; approved C-Off credits can be used within 30 calendar days through a separately approved C-Off leave request. The router uses shared auth, database, serialization and audit helpers.

- `student.py` — authenticated student self-service APIs for profile, academics, fees, scholarships, attendance, timetable, notices, learning resources and support.

# KMCT ERP — Code Structure Guide

This project has one shared backend/database and separate frontend/API areas for each role. Keep portal-specific work in that role's folder. Shared authentication, database models, API client, and styling live in shared locations.

## Frontend — `frontend/src`

```text
src/
├── app/
│   └── AppRouter.jsx
├── portals/
│   ├── super-admin/
│   │   └── SuperAdminPortal.jsx
│   ├── finance-admin/
│   │   └── FinanceAdminPortal.jsx
│   ├── hr-admin/
│   │   └── HRAdminPortal.jsx
│   └── faculty/
│       ├── FacultyPortal.jsx
│       ├── faculty.css
│       ├── utils.js
│       ├── components/
│       │   └── Shared.jsx
│       └── pages/
│           ├── OverviewPages.jsx
│           ├── AcademicPages.jsx
│           ├── RequestPages.jsx
│           └── ApprovalsPages.jsx
└── shared/
    ├── api/client.js
    ├── auth/Login.jsx
    └── styles/main.css
```

- `AppRouter.jsx` reads the authenticated role and opens the correct portal.
- The three admin portal components contain their own navigation and screens.
- `FacultyPortal.jsx` is the Faculty/HOD/Principal shell and sidebar router.
- `pages/OverviewPages.jsx` contains dashboard, profile and Faculty attendance pages.
- `pages/AcademicPages.jsx` contains classes, students, attendance entry, marks, lesson plans, calendar, LMS, feedback and notices.
- `pages/RequestPages.jsx` contains Faculty leave and OD/C-Off request screens.
- `pages/ApprovalsPages.jsx` contains HOD/Principal review screens and the employee directory.
- `components/Shared.jsx` provides reusable page headers, tables, status labels, forms, loading and error components.
- `utils.js` contains shared date, number-formatting and role-label helpers.
- `faculty.css` contains Faculty-specific layout and workflow styles.
- `shared/api/client.js` attaches the access token to API requests.
- `shared/auth/Login.jsx` is the common login screen.
- `shared/styles/main.css` contains the shared application theme and layout primitives.

## Backend — `backend/app`

```text
app/
├── core/
│   └── dependencies.py
├── routers/
│   ├── auth.py
│   ├── super_admin.py
│   ├── finance_admin.py
│   ├── hr_admin.py
│   └── faculty.py
├── database.py
├── models.py
├── security.py
├── seed.py
└── main.py
```

- `routers/super_admin.py`: Main Admin APIs.
- `routers/finance_admin.py`: Finance APIs.
- `routers/hr_admin.py`: HR APIs.
- `routers/faculty.py`: Faculty academic APIs and HOD/Principal approval APIs.
- `routers/auth.py`: shared login and current-user APIs.
- `core/dependencies.py`: token validation, role helper dependencies, serialization and audit logging.
- `models.py`: SQLAlchemy table definitions shared by all portals. Do not create a separate database per portal.
- `seed.py`: local development roles, users and starter data.
- `main.py`: app creation and router registration.
- `alembic/versions/0002_faculty_academic.py`: migration for new faculty academic tables.

## Where to make common changes

| Change | File |
|---|---|
| Add or update a login role | `backend/app/seed.py`, `backend/app/routers/auth.py`, `backend/app/core/dependencies.py`, `frontend/src/app/AppRouter.jsx` |
| Add a database table | `backend/app/models.py` and an Alembic revision |
| Add Faculty academic API | `backend/app/routers/faculty.py` |
| Change Faculty / HOD / Principal UI | `frontend/src/portals/faculty/FacultyPortal.jsx` |
| Change shared login/token handling | `frontend/src/shared/auth/Login.jsx`, `frontend/src/shared/api/client.js` |
| Change shared visual styles | `frontend/src/shared/styles/main.css` |

## Request flow

1. `main.jsx` starts React.
2. `AppRouter.jsx` checks the user's role.
3. The matching role portal renders.
4. The portal calls the shared API client.
5. FastAPI validates the JWT and role.
6. The role router reads/writes shared PostgreSQL records.
7. Important changes create audit log entries.

## Student Portal

Frontend: `frontend/src/portals/student/`
- `StudentPortal.jsx` — Student navigation, shared shell, role-specific layout.
- `pages/StudentPages.jsx` — dashboard, profile, academics, fee views, scholarships, payments, attendance, timetable, calendar, learning materials, notices and support screens.
- `student.css` — Student-specific styles using the same KMCT blue theme and shared design tokens.

Backend: `backend/app/routers/student.py`
- All student APIs resolve the authenticated account through `StudentPortalProfile`.
- Student data is always scoped to the linked student and institution.
- Scholarship applications and support requests are stored as student-owned records.
- Online payment remains disabled until a real server-side gateway integration and signed callback verification are configured.

Database additions:
- `student_portal_profiles` — links one student login to one student master record.
- `student_scholarship_applications` — student scholarship requests and review status.
- `student_support_tickets` — student help and support requests.

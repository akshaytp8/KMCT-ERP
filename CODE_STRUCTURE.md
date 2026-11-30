# KMCT ERP — Code Structure Guide

This project has one shared backend/database and separate frontend and API areas for each role. Keep portal-specific screens and endpoints in that role's folder. Authentication, database models, API client, audit helpers and the theme remain shared.

## Frontend — `frontend/src`

```text
src/
├── app/
│   └── AppRouter.jsx
├── portals/
│   ├── super-admin/
│   ├── admin/
│   │   ├── AdminPortal.jsx
│   │   ├── admin.css
│   │   └── pages/
│   │       ├── DashboardPage.jsx
│   │       ├── StudentsPage.jsx
│   │       ├── AcademicPages.jsx
│   │       ├── CommunicationPages.jsx
│   │       └── ReportsPage.jsx
│   ├── finance-admin/
│   ├── hr-admin/
│   ├── faculty/
│   │   ├── FacultyPortal.jsx
│   │   ├── components/Shared.jsx
│   │   └── pages/
│   │       ├── OverviewPages.jsx
│   │       ├── AcademicPages.jsx
│   │       ├── RequestPages.jsx
│   │       └── ApprovalsPages.jsx
│   └── student/
└── shared/
    ├── api/client.js
    ├── auth/Login.jsx
    └── styles/main.css
```

- `app/AppRouter.jsx`: checks the authenticated user's role and opens the correct portal.
- `portals/admin/AdminPortal.jsx`: Institution Admin shell, sidebar and page navigation.
- `portals/admin/pages/DashboardPage.jsx`: Admin dashboard and quick actions.
- `portals/admin/pages/StudentsPage.jsx`: admission, student master/profile, bulk import, documents, academic mapping, promotion, status and Student Portal account creation.
- `portals/admin/pages/AcademicPages.jsx`: attendance monitoring, timetable and faculty allocation.
- `portals/admin/pages/CommunicationPages.jsx`: notices and institution user access.
- `portals/admin/pages/ReportsPage.jsx`: student and academic reports.
- `portals/faculty/FacultyPortal.jsx`: Faculty/HOD/Principal shell and role-specific navigation.
- `portals/faculty/pages/RequestPages.jsx`: Faculty leave, OD/C-Off and self-appraisal.
- `portals/faculty/pages/ApprovalsPages.jsx`: HOD/Principal HR approvals, appraisal review, attendance correction review and marks verification.
- `shared/api/client.js`: sends authenticated API requests and supports protected file upload/download.
- `shared/auth/Login.jsx`: common login screen.
- `shared/styles/main.css`: shared KMCT blue-and-white design theme and layout primitives.

## Backend — `backend/app`

```text
app/
├── core/
│   └── dependencies.py
├── routers/
│   ├── auth.py
│   ├── super_admin.py
│   ├── admin.py
│   ├── finance_admin.py
│   ├── hr_admin.py
│   ├── faculty.py
│   └── student.py
├── database.py
├── models.py
├── security.py
├── seed.py
└── main.py
```

- `routers/super_admin.py`: global institution configuration, roles, users, permissions, workflows and reports.
- `routers/admin.py`: institution-level admissions, student master, documents, academic mappings, attendance monitoring, class allocations, notices and reports.
- `routers/finance_admin.py`: fee and financial operations.
- `routers/hr_admin.py`: employee and HR operations, appraisal creation and final HR appraisal approval.
- `routers/faculty.py`: Faculty academic actions and HOD/Principal review actions, including HOD appraisal evaluation and Principal appraisal review.
- `routers/student.py`: student self-service APIs.
- `routers/auth.py`: shared login and current-user APIs.
- `core/dependencies.py`: JWT validation, role authentication, serialization and audit logging.
- `models.py`: shared SQLAlchemy tables for every portal. Do not create a separate database per portal.
- `seed.py`: local development roles, permissions, users and starter data.
- `main.py`: FastAPI app creation and router registration.

## Where to make common changes

| Change | File |
|---|---|
| Add or update a login role | `backend/app/seed.py`, `backend/app/routers/auth.py`, `backend/app/core/dependencies.py`, `frontend/src/app/AppRouter.jsx` |
| Add a database table | `backend/app/models.py` and a new Alembic revision |
| Add Institution Admin APIs | `backend/app/routers/admin.py` |
| Change Institution Admin screens | `frontend/src/portals/admin/` |
| Add Finance APIs | `backend/app/routers/finance_admin.py` |
| Add HR APIs | `backend/app/routers/hr_admin.py` |
| Change Faculty/HOD/Principal APIs | `backend/app/routers/faculty.py` |
| Change Faculty/HOD/Principal screens | `frontend/src/portals/faculty/` |
| Change shared login/token handling | `frontend/src/shared/auth/Login.jsx`, `frontend/src/shared/api/client.js` |
| Change shared styles | `frontend/src/shared/styles/main.css` |

## Request flow

1. `main.jsx` starts React.
2. `AppRouter.jsx` checks the role returned by the authenticated API.
3. The matching portal renders.
4. The portal calls the shared API client.
5. FastAPI validates the JWT and role.
6. The role router reads or updates the shared PostgreSQL records.
7. Important changes create audit log entries.

## HOD, Principal and appraisal sequence

- Faculty submits employee self-appraisal.
- HOD performs the HOD evaluation (`Pending HOD` → `Pending Principal`).
- Principal performs the Principal review (`Pending Principal` → `Pending HR`).
- HR completes the HR review and final approval (`Pending HR` → `Final Approved` or `Rejected`).
- HR leave/OD/C-Off Level 1 and Level 2 approvals remain HOD then Principal.
- HOD also reviews attendance corrections and submitted internal assessment marks.

## Admin document uploads

- `backend/app/routers/admin.py` stores document metadata and serves protected downloads.
- Local Docker stores files in the named `kmct_uploads` volume.
- Allowed types: PDF, JPG, PNG and DOCX, up to 10 MB per file.
- Production should move to private object storage with access controls, malware scanning and retention policies.

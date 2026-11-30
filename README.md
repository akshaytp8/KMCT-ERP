# KMCT ERP — Multi-Portal Application

KMCT ERP is a centralised, multi-institution educational ERP. The portals share one FastAPI backend and one PostgreSQL database. Access is controlled by authenticated roles; records are scoped to the user's institution.

## Portals currently included

| Portal / role | Main areas |
|---|---|
| Main Admin / `SUPERADMIN` | Institution and academic masters, user/role/permission management, portal access, approval workflows, notifications, audit logs and reports |
| Finance Admin / `FINANCE_ADMIN` | Finance dashboard, fee heads/categories/structures, student fee assignment and ledger, scholarships, installments, collection reports, receipt series, payment configuration and chart of accounts |
| HR Admin / `HR_ADMIN` | Employee master, HR attendance, leave request monitoring, OD/C-Off monitoring, appraisal records and HR audit logs |
| Faculty / `FACULTY` | Profile, timetable, classes, student list and authorised profiles, faculty attendance, student attendance entry, correction requests, internal assessments/marks, lesson plans, calendar, LMS materials/assignments, feedback, notices, leave and OD/C-Off requests |
| HOD / `HOD` | Level 1 leave, OD and C-Off approvals; attendance correction review; internal mark verification; employee directory |
| Principal / `PRINCIPAL` | Level 2 final approvals for leave, OD and C-Off; employee directory |

The Faculty screenshot also shows the leave request path: Faculty submits → HOD approves/rejects at Level 1 → an approved request moves to Principal → Principal provides final approval. A Principal cannot approve a request that is still awaiting HOD review. The faculty leave form checks the employee's available leave balance before submission.

## Run with Docker Compose

1. Install and start Docker Desktop.
2. Copy `.env.example` to `.env`.
3. Change the JWT secret and all default passwords before using this outside a local demo.
4. From this project folder, run:

   ```bash
   docker compose up --build
   ```

5. Open `http://localhost:5173`. The API documentation is at `http://localhost:8000/docs`.

The backend creates missing tables on startup and seeds the National College of Pharmacy pilot institution and local demo accounts. The database volume is persistent. When using an existing database, back up the data before replacing the project; the updated startup creates newly-added tables but does not delete existing records.

## First-run demo accounts

| Role | Username | Default password |
|---|---|---|
| Super Admin | `admin` | `ChangeMe123!` |
| Finance Admin | `finance` | `Finance123!` |
| HR Admin | `hr` | `HRAdmin123!` |
| Faculty | `faculty` | `Faculty123!` |
| HOD | `hod` | `HOD123!` |
| Principal | `principal` | `Principal123!` |

Set the corresponding `*_PASSWORD` values in `.env` before first startup. Seeded demo users are for local development only; replace them with approved user accounts and strong credentials before deployment.

If Faculty/HOD/Principal login fails after upgrading an existing database, run this one-time local recovery command from the project root: `docker compose exec backend python -m app.reset_demo_portal_users`. It repairs the three demo users (including stale passwords or role assignments) without deleting the database. Then try the credentials above again. This command resets these demo passwords to the documented defaults; do not use it in production.

## Project structure

```text
KMCT_ERP_Organized/
├── frontend/
│   └── src/
│       ├── app/AppRouter.jsx
│       ├── portals/
│       │   ├── super-admin/
│       │   ├── finance-admin/
│       │   ├── hr-admin/
│       │   └── faculty/
│       └── shared/
│           ├── api/
│           ├── auth/
│           └── styles/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── super_admin.py
│   │   │   ├── finance_admin.py
│   │   │   ├── hr_admin.py
│   │   │   └── faculty.py
│   │   ├── models.py
│   │   ├── seed.py
│   │   ├── security.py
│   │   └── main.py
│   └── alembic/
└── docker-compose.yml
```

## Backend and data design

- All portals call one API and share the same PostgreSQL database.
- `backend/app/models.py` contains common and module-specific SQLAlchemy models.
- `backend/app/routers/` contains role-specific API endpoints.
- `backend/app/core/dependencies.py` contains shared token validation, serialization and audit helpers.
- Every new academic record has institution scoping where appropriate.
- Alembic revision `0002_faculty_academic` creates the Faculty academic and approval tables for databases that have already applied the first revision. The development startup also calls `Base.metadata.create_all()` to create missing tables.

## Faculty and academic workflow

- Faculty class access is restricted to classes assigned to that faculty user.
- Faculty can view only students mapped to their assigned classes.
- Student attendance is stored separately from employee/biometric attendance.
- Marks are saved as draft or submitted; HOD can verify submitted marks.
- Attendance corrections are sent to HOD for review.
- Faculty leave requests are checked against `hr_leave_balances`; approval at Principal level deducts approved days from the balance.
- OD and C-Off requests use the same HOD → Principal approval stages.
- LMS entries currently store a resource URL and assignment metadata. Direct binary file upload / S3 integration is not yet included.

## Important implementation boundaries

- Real payment gateway verification, bank reconciliation and refund posting need gateway/accounting integration.
- Biometric device connectivity remains pending.
- LMS content stores a link, not an uploaded file.
- Student Portal and Admin Portal are not yet included in this package.
- Faculty / HOD / Principal seeded accounts and sample students/classes are development data. Replace them with actual institution records after the Admin/HR data import process is approved.
- Before production, run the full functional, integration, role-permission, institution-isolation, security, backup/restore and User Acceptance Testing (UAT) specified in the project plan. Do not treat the local smoke tests as production sign-off.

## Run without Docker (development)

Backend (Python 3.11+):

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Set `DATABASE_URL`, `JWT_SECRET` and the role passwords in the environment first. The frontend API base defaults to `http://localhost:8000`; set `VITE_API_BASE_URL` when the API is hosted elsewhere.

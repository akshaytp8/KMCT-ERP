# KMCT ERP — Multi-Portal Educational ERP

KMCT ERP is a centralised, multi-institution educational ERP for the KMCT group. All portals share one FastAPI backend and one PostgreSQL database. Access is controlled by authenticated roles, and institution-scoped records are restricted to the user's institution.

## Portals included

| Portal / role | Main responsibilities |
|---|---|
| Main Admin / `SUPERADMIN` | Institution and academic masters, users, roles, permissions, portal access, approval workflows, notifications, audit logs, institution reports and faculty leave type/entitlement management |
| Institution Admin / `ADMIN` | Student admission and master, bulk import, student profiles/documents, academic mapping and promotion, status management, attendance monitoring, timetable and faculty allocation, notices, user access and academic reports |
| Finance Admin / `FINANCE_ADMIN` | Fee heads/categories/structures, student fee assignment and ledger, offline payment entry and receipts, scholarships, installments, payment configuration, receipt series, collection reports and chart of accounts |
| HR Admin / `HR_ADMIN` | Employee master and faculty classification, HR attendance, leave type and policy quota management, individual balances, OD/C-Off monitoring, employee appraisal workflow, HR review and final appraisal approval |
| Faculty / `FACULTY` | Profile, timetable, classes, students and authorised profiles, faculty attendance, student attendance entry, correction requests, internal assessments/marks, lesson plans, academic calendar, LMS resources, feedback, notices, leave and OD/C-Off requests |
| HOD / `HOD` | Level 1 HR request approvals, attendance correction review, submitted internal-mark verification and HOD evaluation in employee appraisal |
| Principal / `PRINCIPAL` | Level 2 HR request approvals and Principal review in employee appraisal |
| Student / `STUDENT` | Profile, academic details, fee views, scholarship application/status, payment status/history, receipts, attendance, timetable, notices and support |

The Institution Admin portal implements the 18 screens listed in Section 5.3 of the project plan. Financial configuration and transactions remain with Finance Admin unless KMCT explicitly authorises otherwise.

## Institution Admin portal

The Admin portal contains the following areas:

- **Dashboard:** student, active course, batch, class and attendance summaries.
- **Student Admission:** create a student master record and optional contact/guardian information.
- **Student Master and Profile:** search, view and update student identity, contact, course, batch and status.
- **Student Bulk Import:** import rows in CSV order `student_no, full_name, course, batch, status`; duplicate student numbers are skipped and reported.
- **Student Document Management:** upload and download PDF, JPG, PNG or DOCX files (maximum 10 MB per file).
- **Course / Batch, Academic Year and Semester Mapping:** view common academic masters configured by Super Admin and map students to them.
- **Student Promotion:** record academic-year, course, batch and semester progression with an effective date and history.
- **Student Status Management:** maintain active, inactive, on-hold, graduated or transferred status.
- **Attendance Monitoring:** institution-wide view of student attendance entries recorded by Faculty.
- **Timetable Management and Faculty Allocation:** create and maintain class schedules, assign an active Faculty account and map students to a class.
- **Notices and Communication:** publish notices to Students, Faculty or everyone.
- **User Access Management:** view institution users and provision Student Portal accounts for admitted students.
- **Student Reports and Academic Reports:** student counts by course/status and academic class/attendance summaries.

Student master ownership remains with Institution Admin. Faculty owns classroom academic activity and attendance entry; Admin has an institution-wide monitoring view.

## Faculty, HOD and Principal workflow

The Faculty portal includes classroom functions such as attendance, internal marks, lesson plans, timetable, academic calendar, LMS links, feedback and notices.

The HR leave workflow follows the specified two-level approval sequence:

1. Faculty submits a leave request; the request is checked against the available leave balance.
2. HOD / Reporting Manager performs Level 1 approval or rejection.
3. An approved Level 1 request moves to Principal / authorised approver for Level 2.
4. Approved leave is reflected in the leave balance. The Principal cannot approve a request that is still awaiting HOD review.

OD and C-Off requests also move through HOD and Principal stages. Final OD approval records the requested date as On Duty. Approved C-Off credits can be used within 30 calendar days of the earned date; C-Off leave requests use the same two-level approval and are rejected if there are no unexpired credits. HR attendance is calculated from punch times: under 4 hours is Absent, 4 to under 8 hours is Half Day, and 8 hours or more is Present.

The Employee Appraisal workflow now follows the sequence specified in the FinHR plan:

1. Employee / Faculty submits a self-appraisal rating.
2. HOD records the HOD evaluation.
3. Principal records the Principal review.
4. HR records the HR rating and final approval or rejection.

HOD and Principal are approver roles within the Faculty/academic workspace; they are not separate full administrative portals in the FinHR document.

## Run with Docker Compose

1. Install and start Docker Desktop.
2. Copy `.env.example` to `.env`.
3. Change `JWT_SECRET` and all default passwords before using this outside a local demo.
4. From this project folder, run:

   ```bash
   docker compose up --build
   ```

5. Open `http://localhost:5173`. The API documentation is at `http://localhost:8000/docs`.

The backend creates missing tables on startup and seeds the National College of Pharmacy pilot institution and local demo accounts. The PostgreSQL data and uploaded student documents use named Docker volumes. Back up data before replacing an existing project folder or database volume.

## First-run demo accounts

| Role | Username | Default password |
|---|---|---|
| Super Admin | `admin` | `ChangeMe123!` |
| Institution Admin | `adminoffice` | `Admin123!` |
| Finance Admin | `finance` | `Finance123!` |
| HR Admin | `hr` | `HRAdmin123!` |
| Faculty | `faculty` | `Faculty123!` |
| HOD | `hod` | `HOD123!` |
| Principal | `principal` | `Principal123!` |
| Student | `student` | `Student123!` |

Set the corresponding role passwords in `.env` before first startup. Seeded demo users and starter student/class data are for local development only. Replace them with approved institution records and strong credentials before deployment.

## Project structure

```text
KMCT_ERP_Organized/
├── frontend/
│   └── src/
│       ├── app/AppRouter.jsx
│       ├── portals/
│       │   ├── super-admin/
│       │   ├── admin/
│       │   │   ├── AdminPortal.jsx
│       │   │   ├── admin.css
│       │   │   └── pages/
│       │   │       ├── DashboardPage.jsx
│       │   │       ├── StudentsPage.jsx
│       │   │       ├── AcademicPages.jsx
│       │   │       ├── CommunicationPages.jsx
│       │   │       └── ReportsPage.jsx
│       │   ├── finance-admin/
│       │   ├── hr-admin/
│       │   ├── faculty/
│       │   └── student/
│       └── shared/
│           ├── api/client.js
│           ├── auth/Login.jsx
│           └── styles/main.css
├── backend/
│   ├── app/
│   │   ├── core/dependencies.py
│   │   ├── routers/
│   │   │   ├── auth.py
│   │   │   ├── super_admin.py
│   │   │   ├── admin.py
│   │   │   ├── finance_admin.py
│   │   │   ├── hr_admin.py
│   │   │   ├── faculty.py
│   │   │   └── student.py
│   │   ├── models.py
│   │   ├── seed.py
│   │   ├── security.py
│   │   └── main.py
│   └── alembic/versions/
└── docker-compose.yml
```

## Backend and data design

- All portals call one API and share one PostgreSQL database.
- `backend/app/models.py` contains shared SQLAlchemy models for institutions, users, students, employees, finance, HR and academic records.
- `backend/app/routers/` contains role-specific API endpoints.
- `backend/app/core/dependencies.py` contains shared JWT validation, serialization and audit helpers.
- `backend/app/seed.py` creates development roles, permissions, users and starter data.
- `backend/app/main.py` creates the FastAPI application and registers each router.
- Alembic revision `0004_admin_portal` adds the Admin student profile, document registry and academic history tables. The development startup also creates missing tables, but it does not replace a proper production migration process.

## Student document storage

For the local Docker setup, uploaded student documents are stored in the `kmct_uploads` Docker volume under `/app/uploads/student-documents`. Access to download and delete a document is authenticated and institution-scoped.

For production deployment, use a private object-storage bucket (for example AWS S3), signed/authorised downloads, malware scanning, retention policy and backups. The current implementation uses the Docker volume and is not an AWS S3 integration.

## Implementation boundaries and pending integrations

- **Payments:** Finance Admin can record offline payments; receipts use the institution's active receipt series when configured. The Student Portal can submit online payment requests, which remain Pending and visible to Finance until a real gateway integration is configured. Gateway initiation, signed callback verification and reconciliation must be implemented and tested before live payments.
- **Biometric attendance:** physical biometric device connectivity remains pending. HR's manual attendance functions are separate from Faculty student attendance.
- **LMS:** Faculty LMS entries currently store resource URLs and assignment metadata; direct file upload / S3 integration is not included.
- **Admin academic masters:** Super Admin owns common academic master configuration. Admin consumes those master records and maps students/classes against them.
- **Student Portal:** examination/results, library, hostel, transport, certificates and grievance management are listed as future modules in the FinHR document and are not represented as completed features.

Before production, complete functional, integration, role-permission, institution-isolation, security, backup/restore and User Acceptance Testing (UAT). The local API smoke tests are not production sign-off.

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

Set `DATABASE_URL`, `JWT_SECRET`, document storage path and role passwords in the environment first. The frontend API base defaults to `http://localhost:8000`; set `VITE_API_BASE_URL` when the API is hosted elsewhere.

## Latest implementation update

This project copy includes institution-aware master and transaction entry, HR Punch In / Punch Out attendance with duration-based status, approved OD attendance, expiring C-Off balances, default-Present faculty attendance, removal of the HR Audit Logs screen, and selective duplicate actions for repeatable master records. Super Admin is the only role that manages institutions and courses. See [`BUILD_NOTES.md`](BUILD_NOTES.md) for the complete change list, validation performed and deployment notes.

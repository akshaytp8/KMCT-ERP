# KMCT ERP – Code Structure Guide

This update reorganises the project by portal role. The goal is to make it clear where to work without changing the existing API URLs, database tables, or portal functionality.

## Frontend (`frontend/src`)

```text
src/
├── app/
│   └── AppRouter.jsx                 # Checks login role and opens the correct portal
├── portals/
│   ├── super-admin/
│   │   └── SuperAdminPortal.jsx      # Super Admin screens and page components
│   ├── finance-admin/
│   │   └── FinanceAdminPortal.jsx    # Finance Admin screens and page components
│   └── hr-admin/
│       └── HRAdminPortal.jsx         # HR Admin screens and page components
├── shared/
│   ├── api/client.js                 # Common API calls and login token handling
│   ├── auth/Login.jsx                # Shared login screen
│   └── styles/main.css               # Shared styling for all portals
├── App.jsx                           # Small application entry point
└── main.jsx                          # React bootstrap
```

**Where to edit:** Super Admin screens → `portals/super-admin`; Finance screens → `portals/finance-admin`; HR screens → `portals/hr-admin`. Do not duplicate API token logic or global CSS in a portal folder.

## Backend (`backend/app`)

```text
app/
├── core/
│   └── dependencies.py               # Authentication, access checks, audit, serialization
├── routers/
│   ├── super_admin.py                # /api/admin/* endpoints
│   ├── finance_admin.py              # /api/finance/* endpoints
│   ├── hr_admin.py                   # /api/hr/* endpoints
│   └── auth.py                       # Shared /api/auth/* endpoints
├── database.py                       # SQLAlchemy engine and DB session
├── models.py                         # Shared database table definitions
├── security.py                       # Password hashing and JWT helpers
├── seed.py                           # Initial roles, permissions and demo users
└── main.py                           # FastAPI app, startup and router registration
```

**Where to edit:** Super Admin APIs → `routers/super_admin.py`; Finance APIs → `routers/finance_admin.py`; HR APIs → `routers/hr_admin.py`. Shared database models stay in `models.py` because all portals use one PostgreSQL database.

## Request path

1. `main.jsx` starts React.
2. `AppRouter.jsx` checks the signed-in role.
3. The role-specific portal displays its own navigation and screens.
4. The portal calls the shared API client.
5. FastAPI `main.py` registers the role router.
6. That router uses shared authentication/database helpers and shared SQLAlchemy models.

## Start the application

From the project root, use the existing Docker Compose workflow:

```bash
docker compose up --build
```

Frontend: http://localhost:5173  
API docs: http://localhost:8000/docs

The API route paths are kept the same, so frontend API calls should continue to work without endpoint changes.

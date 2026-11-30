# Backend API routers

Each file owns the API endpoints for one portal:

- `super_admin.py` — `/api/admin/*`
- `finance_admin.py` — `/api/finance/*`
- `hr_admin.py` — `/api/hr/*`
- `auth.py` — shared `/api/auth/*`

All routers use shared SQLAlchemy models from `app/models.py`, the database session from `app/database.py`, and common authentication / audit helpers from `app/core/dependencies.py`.

When adding an endpoint, add it to the matching role router and keep the existing `/api/...` route naming convention.

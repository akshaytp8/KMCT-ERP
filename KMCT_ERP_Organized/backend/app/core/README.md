# Shared backend core

`dependencies.py` provides shared authentication, access checks, serialization, audit logging and request-value conversion. Keep common logic here; keep portal-specific endpoint functions in `app/routers/`.

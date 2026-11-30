"""KMCT ERP API application entry point.

Keep this file small: shared setup belongs here; role-specific endpoints are in app/routers.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from .database import Base, engine, SessionLocal
from .seed import seed_database
from .routers import auth, super_admin, finance_admin, hr_admin, faculty, student, admin

app = FastAPI(
    title="KMCT ERP API",
    version="1.0.0",
    description="Centralised multi-institution ERP with role-specific portals.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(super_admin.router)
app.include_router(finance_admin.router)
app.include_router(hr_admin.router)
app.include_router(faculty.router)
app.include_router(student.router)
app.include_router(admin.router)


@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
    # create_all creates new tables but does not add columns to existing tables.
    # Keep this additive change safe for existing local Docker volumes as well.
    columns = {column["name"] for column in inspect(engine).get_columns("fee_assignments")}
    if "fee_head_id" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE fee_assignments ADD COLUMN fee_head_id INTEGER REFERENCES fee_heads(id)"))
        with engine.begin() as connection:
            connection.execute(text("CREATE INDEX IF NOT EXISTS ix_fee_assignments_fee_head_id ON fee_assignments (fee_head_id)"))
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "kmct-erp-api"}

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
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://kmct-erp-1.onrender.com",
    ],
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
    fee_structure_columns = {
        column["name"] for column in inspect(engine).get_columns("fee_structures")
    }
    if "batch_id" not in fee_structure_columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE fee_structures ADD COLUMN batch_id INTEGER REFERENCES batches(id)"
            ))
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE INDEX IF NOT EXISTS ix_fee_structures_batch_id ON fee_structures (batch_id)"
        ))
        connection.execute(text("""
            UPDATE fee_structures AS fs
            SET batch_id = (
                SELECT MIN(b.id)
                FROM batches AS b
                WHERE b.label = fs.academic_year
                  AND b.course_id = fs.course_id
                  AND b.institution_id = fs.institution_id
            )
            WHERE fs.batch_id IS NULL
              AND fs.academic_year IS NOT NULL
              AND (
                SELECT COUNT(*)
                FROM batches AS b
                WHERE b.label = fs.academic_year
                  AND b.course_id = fs.course_id
                  AND b.institution_id = fs.institution_id
              ) = 1
        """))
    payment_columns = {column["name"] for column in inspect(engine).get_columns("payments")}
    payment_column_definitions = {
        "payment_mode": "VARCHAR(50) NOT NULL DEFAULT 'Online'",
        "receipt_number": "VARCHAR(100)",
        "payment_reference": "VARCHAR(120)",
        "remarks": "TEXT",
    }
    with engine.begin() as connection:
        for column_name, definition in payment_column_definitions.items():
            if column_name not in payment_columns:
                connection.execute(text(f"ALTER TABLE payments ADD COLUMN {column_name} {definition}"))
        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ix_payments_receipt_number ON payments (receipt_number)"
        ))
    employee_columns = {column["name"] for column in inspect(engine).get_columns("employees")}
    if "faculty_type" not in employee_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE employees ADD COLUMN faculty_type VARCHAR(30)"))
    leave_type_columns = {column["name"] for column in inspect(engine).get_columns("hr_leave_types")}
    if "faculty_type" not in leave_type_columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE hr_leave_types ADD COLUMN faculty_type VARCHAR(30) NOT NULL DEFAULT 'ALL'"
            ))
    with engine.begin() as connection:
        connection.execute(text(
            "UPDATE employees SET faculty_type = 'TEACHING' WHERE faculty_type = 'TECHNICAL'"
        ))
        connection.execute(text(
            "UPDATE employees SET faculty_type = 'NON_TEACHING' WHERE faculty_type = 'NON_TECHNICAL'"
        ))
        connection.execute(text(
            "UPDATE hr_leave_types SET faculty_type = 'TEACHING' WHERE faculty_type = 'TECHNICAL'"
        ))
        connection.execute(text(
            "UPDATE hr_leave_types SET faculty_type = 'NON_TEACHING' WHERE faculty_type = 'NON_TECHNICAL'"
        ))
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "kmct-erp-api"}

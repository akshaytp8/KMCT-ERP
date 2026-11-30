"""Create Faculty / HOD / Principal academic workflow tables.

Revision ID: 0002_faculty_academic
Revises: 0001_initial
"""
from alembic import op
from app.database import Base
from app import models  # noqa: F401 - register metadata

revision = "0002_faculty_academic"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

NEW_TABLES = [
    "faculty_profiles", "faculty_classes", "faculty_class_students",
    "student_class_attendance", "attendance_correction_requests",
    "internal_assessments", "assessment_marks", "lesson_plans",
    "academic_calendar_events", "lms_content", "student_feedback",
    "faculty_notices", "hr_leave_balances",
]

def upgrade():
    bind = op.get_bind()
    for table_name in NEW_TABLES:
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)

def downgrade():
    bind = op.get_bind()
    for table_name in reversed(NEW_TABLES):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)

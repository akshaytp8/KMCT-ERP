"""Student self-service portal tables.

Revision ID: 0003_student_portal
Revises: 0002_faculty_academic
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect
from app.database import Base
from app import models  # noqa: F401

revision = "0003_student_portal"
down_revision = "0002_faculty_academic"
branch_labels = None
depends_on = None

NEW_TABLES = ["student_portal_profiles", "student_scholarship_applications", "student_support_tickets"]

def upgrade():
    bind = op.get_bind()
    for table_name in NEW_TABLES:
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)
    columns = {column["name"] for column in inspect(bind).get_columns("fee_assignments")}
    if "fee_head_id" not in columns:
        op.add_column("fee_assignments", sa.Column("fee_head_id", sa.Integer(),
            sa.ForeignKey("fee_heads.id"), nullable=True))
        op.create_index("ix_fee_assignments_fee_head_id", "fee_assignments", ["fee_head_id"])

def downgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in inspect(bind).get_columns("fee_assignments")}
    if "fee_head_id" in columns:
        op.drop_index("ix_fee_assignments_fee_head_id", table_name="fee_assignments")
        op.drop_column("fee_assignments", "fee_head_id")
    for table_name in reversed(NEW_TABLES):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)

"""Add institution Admin portal student profile, documents and academic history.

Revision ID: 0004_admin_portal
Revises: 0003_student_portal
"""
from alembic import op
from app.database import Base
from app import models  # noqa: F401

revision = "0004_admin_portal"
down_revision = "0003_student_portal"
branch_labels = None
depends_on = None

NEW_TABLES = ["admin_student_profiles", "admin_student_documents", "student_academic_history"]

def upgrade():
    bind = op.get_bind()
    for table_name in NEW_TABLES:
        Base.metadata.tables[table_name].create(bind=bind, checkfirst=True)

def downgrade():
    bind = op.get_bind()
    for table_name in reversed(NEW_TABLES):
        Base.metadata.tables[table_name].drop(bind=bind, checkfirst=True)

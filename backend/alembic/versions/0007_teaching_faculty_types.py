"""Rename faculty classifications to teaching and non-teaching.

Revision ID: 0007_teaching_faculty_types
Revises: 0006_faculty_leave_types
"""
from alembic import op

revision = "0007_teaching_faculty_types"
down_revision = "0006_faculty_leave_types"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        "UPDATE employees SET faculty_type = 'TEACHING' "
        "WHERE faculty_type = 'TECHNICAL'"
    )
    op.execute(
        "UPDATE employees SET faculty_type = 'NON_TEACHING' "
        "WHERE faculty_type = 'NON_TECHNICAL'"
    )
    op.execute(
        "UPDATE hr_leave_types SET faculty_type = 'TEACHING' "
        "WHERE faculty_type = 'TECHNICAL'"
    )
    op.execute(
        "UPDATE hr_leave_types SET faculty_type = 'NON_TEACHING' "
        "WHERE faculty_type = 'NON_TECHNICAL'"
    )


def downgrade():
    op.execute(
        "UPDATE employees SET faculty_type = 'TECHNICAL' "
        "WHERE faculty_type = 'TEACHING'"
    )
    op.execute(
        "UPDATE employees SET faculty_type = 'NON_TECHNICAL' "
        "WHERE faculty_type = 'NON_TEACHING'"
    )
    op.execute(
        "UPDATE hr_leave_types SET faculty_type = 'TECHNICAL' "
        "WHERE faculty_type = 'TEACHING'"
    )
    op.execute(
        "UPDATE hr_leave_types SET faculty_type = 'NON_TECHNICAL' "
        "WHERE faculty_type = 'NON_TEACHING'"
    )

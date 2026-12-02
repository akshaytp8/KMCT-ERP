"""Classify employees and leave policies by faculty type.

Revision ID: 0006_faculty_leave_types
Revises: 0005_payment_receipt_details
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0006_faculty_leave_types"
down_revision = "0005_payment_receipt_details"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    employee_columns = {
        column["name"] for column in inspect(bind).get_columns("employees")
    }
    if "faculty_type" not in employee_columns:
        op.add_column(
            "employees",
            sa.Column("faculty_type", sa.String(length=30), nullable=True),
        )

    leave_type_columns = {
        column["name"] for column in inspect(bind).get_columns("hr_leave_types")
    }
    if "faculty_type" not in leave_type_columns:
        op.add_column(
            "hr_leave_types",
            sa.Column(
                "faculty_type",
                sa.String(length=30),
                nullable=False,
                server_default="ALL",
            ),
        )


def downgrade():
    bind = op.get_bind()
    leave_type_columns = {
        column["name"] for column in inspect(bind).get_columns("hr_leave_types")
    }
    if "faculty_type" in leave_type_columns:
        op.drop_column("hr_leave_types", "faculty_type")

    employee_columns = {
        column["name"] for column in inspect(bind).get_columns("employees")
    }
    if "faculty_type" in employee_columns:
        op.drop_column("employees", "faculty_type")

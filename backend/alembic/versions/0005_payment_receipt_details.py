"""Persist payment mode and receipt details.

Revision ID: 0005_payment_receipt_details
Revises: 0004_admin_portal
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0005_payment_receipt_details"
down_revision = "0004_admin_portal"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in inspect(bind).get_columns("payments")}
    if "payment_mode" not in columns:
        op.add_column(
            "payments",
            sa.Column("payment_mode", sa.String(length=50), nullable=False, server_default="Online"),
        )
    if "receipt_number" not in columns:
        op.add_column("payments", sa.Column("receipt_number", sa.String(length=100), nullable=True))
    if "payment_reference" not in columns:
        op.add_column("payments", sa.Column("payment_reference", sa.String(length=120), nullable=True))
    if "remarks" not in columns:
        op.add_column("payments", sa.Column("remarks", sa.Text(), nullable=True))
    indexes = {index["name"] for index in inspect(bind).get_indexes("payments")}
    if "ix_payments_receipt_number" not in indexes:
        op.create_index("ix_payments_receipt_number", "payments", ["receipt_number"], unique=True)


def downgrade():
    bind = op.get_bind()
    indexes = {index["name"] for index in inspect(bind).get_indexes("payments")}
    if "ix_payments_receipt_number" in indexes:
        op.drop_index("ix_payments_receipt_number", table_name="payments")
    columns = {column["name"] for column in inspect(bind).get_columns("payments")}
    for column_name in ("remarks", "payment_reference", "receipt_number", "payment_mode"):
        if column_name in columns:
            op.drop_column("payments", column_name)

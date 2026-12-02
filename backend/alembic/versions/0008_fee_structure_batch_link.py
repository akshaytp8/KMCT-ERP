"""Link fee structures to the batch master.

Revision ID: 0008_fee_structure_batch_link
Revises: 0007_teaching_faculty_types
"""
import sqlalchemy as sa
from alembic import op


revision = "0008_fee_structure_batch_link"
down_revision = "0007_teaching_faculty_types"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {column["name"] for column in inspector.get_columns("fee_structures")}
    if "batch_id" not in columns:
        op.add_column("fee_structures", sa.Column("batch_id", sa.Integer(), nullable=True))

    inspector = sa.inspect(bind)
    foreign_keys = inspector.get_foreign_keys("fee_structures")
    if not any(
        fk.get("constrained_columns") == ["batch_id"]
        and fk.get("referred_table") == "batches"
        and fk.get("referred_columns") == ["id"]
        for fk in foreign_keys
    ):
        op.create_foreign_key(
            "fk_fee_structures_batch_id_batches",
            "fee_structures",
            "batches",
            ["batch_id"],
            ["id"],
        )

    indexes = {index["name"] for index in inspector.get_indexes("fee_structures")}
    if "ix_fee_structures_batch_id" not in indexes:
        op.create_index("ix_fee_structures_batch_id", "fee_structures", ["batch_id"])

    op.execute(
        """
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
        """
    )


def downgrade():
    inspector = sa.inspect(op.get_bind())
    indexes = {index["name"] for index in inspector.get_indexes("fee_structures")}
    if "ix_fee_structures_batch_id" in indexes:
        op.drop_index("ix_fee_structures_batch_id", table_name="fee_structures")

    for fk in inspector.get_foreign_keys("fee_structures"):
        if (
            fk.get("constrained_columns") == ["batch_id"]
            and fk.get("referred_table") == "batches"
            and fk.get("name")
        ):
            op.drop_constraint(fk["name"], "fee_structures", type_="foreignkey")
            break

    columns = {column["name"] for column in inspector.get_columns("fee_structures")}
    if "batch_id" in columns:
        op.drop_column("fee_structures", "batch_id")

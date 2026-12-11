"""add_activity_logs_and_material_blocks

Revision ID: f3b8d91c4e21
Revises: e7a4c2f91b30
Create Date: 2026-12-11 20:00:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import Text
from sqlalchemy.dialects import postgresql


revision: str = "f3b8d91c4e21"
down_revision: Union[str, None] = "e7a4c2f91b30"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=Text()), "postgresql")

    op.create_table(
        "activity_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_user_id", sa.Uuid(), nullable=True),
        sa.Column("actor_name", sa.String(length=120), nullable=False),
        sa.Column("actor_username", sa.String(length=64), nullable=True),
        sa.Column("actor_role", sa.String(length=24), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=40), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("summary", sa.String(length=400), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("activity_logs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_activity_logs_action"), ["action"], unique=False)
        batch_op.create_index(batch_op.f("ix_activity_logs_entity_type"), ["entity_type"], unique=False)
        batch_op.create_index(batch_op.f("ix_activity_logs_created_at"), ["created_at"], unique=False)

    op.create_table(
        "material_blocks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("material_code", sa.String(length=64), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("year", sa.Integer(), nullable=True),
        sa.Column("topic", sa.String(length=150), nullable=True),
        sa.Column("subtopic", sa.String(length=200), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("material_type", sa.String(length=40), nullable=False),
        sa.Column("content_latex", sa.Text(), nullable=False),
        sa.Column("has_tikz", sa.Boolean(), nullable=False),
        sa.Column("has_image", sa.Boolean(), nullable=False),
        sa.Column("asset_files_json", json_type, nullable=True),
        sa.Column("source_file_name", sa.String(length=255), nullable=True),
        sa.Column("tags_json", json_type, nullable=True),
        sa.Column("is_archived", sa.Boolean(), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("material_blocks", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_material_blocks_material_code"), ["material_code"], unique=True)
        batch_op.create_index(batch_op.f("ix_material_blocks_category_id"), ["category_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_material_blocks_topic"), ["topic"], unique=False)
        batch_op.create_index(batch_op.f("ix_material_blocks_subtopic"), ["subtopic"], unique=False)
        batch_op.create_index(batch_op.f("ix_material_blocks_is_archived"), ["is_archived"], unique=False)
        batch_op.create_index(batch_op.f("ix_material_blocks_deleted_at"), ["deleted_at"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("material_blocks", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_material_blocks_deleted_at"))
        batch_op.drop_index(batch_op.f("ix_material_blocks_is_archived"))
        batch_op.drop_index(batch_op.f("ix_material_blocks_subtopic"))
        batch_op.drop_index(batch_op.f("ix_material_blocks_topic"))
        batch_op.drop_index(batch_op.f("ix_material_blocks_category_id"))
        batch_op.drop_index(batch_op.f("ix_material_blocks_material_code"))
    op.drop_table("material_blocks")

    with op.batch_alter_table("activity_logs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_activity_logs_created_at"))
        batch_op.drop_index(batch_op.f("ix_activity_logs_entity_type"))
        batch_op.drop_index(batch_op.f("ix_activity_logs_action"))
    op.drop_table("activity_logs")

"""库存表迁移：余额 inventory 与流水 inventory_txn。

Revision ID: 0004_inventory_tables
Revises: 0003_master_tables
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_inventory_tables"
down_revision: str | None = "0003_master_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "inventory",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("qty_available", sa.Integer(), nullable=False),
        sa.Column("qty_locked", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sku_id", "warehouse_id", name="uq_inventory_sku_warehouse"),
        sa.CheckConstraint("qty_available >= 0", name="ck_inventory_available_non_negative"),
        sa.CheckConstraint("qty_locked >= 0", name="ck_inventory_locked_non_negative"),
    )
    op.create_index("ix_inventory_sku_id", "inventory", ["sku_id"])
    op.create_index("ix_inventory_warehouse_id", "inventory", ["warehouse_id"])
    op.create_table(
        "inventory_txn",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("inventory_id", sa.BigInteger(), nullable=False),
        sa.Column("biz_type", sa.String(length=32), nullable=False),
        sa.Column("biz_no", sa.String(length=64), nullable=False),
        sa.Column("qty_available_change", sa.Integer(), nullable=False),
        sa.Column("qty_locked_change", sa.Integer(), nullable=False),
        sa.Column("qty_available_after", sa.Integer(), nullable=False),
        sa.Column("qty_locked_after", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_inventory_txn_sku_wh_created", "inventory_txn", ["sku_id", "warehouse_id", "created_at"]
    )
    op.create_index("ix_inventory_txn_warehouse_id", "inventory_txn", ["warehouse_id"])
    op.create_index("ix_inventory_txn_biz", "inventory_txn", ["biz_type", "biz_no"])


def downgrade() -> None:
    op.drop_index("ix_inventory_txn_biz", table_name="inventory_txn")
    op.drop_index("ix_inventory_txn_warehouse_id", table_name="inventory_txn")
    op.drop_index("ix_inventory_txn_sku_wh_created", table_name="inventory_txn")
    op.drop_table("inventory_txn")
    op.drop_index("ix_inventory_warehouse_id", table_name="inventory")
    op.drop_index("ix_inventory_sku_id", table_name="inventory")
    op.drop_table("inventory")

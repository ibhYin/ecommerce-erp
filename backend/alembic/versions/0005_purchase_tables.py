"""采购表迁移：采购单、单据行、入库单、入库单行。

Revision ID: 0005_purchase_tables
Revises: 0004_inventory_tables
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_purchase_tables"
down_revision: str | None = "0004_inventory_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "purchase_order",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("po_no", sa.String(length=32), nullable=False),
        sa.Column("supplier_id", sa.BigInteger(), nullable=False),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("total_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("remark", sa.String(length=255), nullable=True),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("po_no"),
    )
    op.create_index("ix_po_supplier_status", "purchase_order", ["supplier_id", "status"])
    op.create_index("ix_po_status_created", "purchase_order", ["status", "created_at"])
    op.create_index("ix_purchase_order_warehouse_id", "purchase_order", ["warehouse_id"])
    op.create_table(
        "purchase_order_item",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("purchase_order_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_code", sa.String(length=64), nullable=False),
        sa.Column("sku_name", sa.String(length=128), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("received_qty", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(18, 4), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("purchase_order_id", "sku_id", name="uq_po_item_po_sku"),
        sa.CheckConstraint("qty > 0", name="ck_po_item_qty_positive"),
        sa.CheckConstraint("received_qty >= 0 AND received_qty <= qty", name="ck_po_item_received"),
    )
    op.create_index("ix_purchase_order_item_sku_id", "purchase_order_item", ["sku_id"])
    op.create_table(
        "purchase_receipt",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("pr_no", sa.String(length=32), nullable=False),
        sa.Column("purchase_order_id", sa.BigInteger(), nullable=False),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("remark", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pr_no"),
    )
    op.create_index(
        "ix_purchase_receipt_purchase_order_id", "purchase_receipt", ["purchase_order_id"]
    )
    op.create_index("ix_purchase_receipt_warehouse_id", "purchase_receipt", ["warehouse_id"])
    op.create_table(
        "purchase_receipt_item",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("purchase_receipt_id", sa.BigInteger(), nullable=False),
        sa.Column("purchase_order_item_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(18, 4), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.CheckConstraint("qty > 0", name="ck_pr_item_qty_positive"),
    )
    op.create_index("ix_pri_receipt", "purchase_receipt_item", ["purchase_receipt_id"])
    op.create_index("ix_purchase_receipt_item_sku_id", "purchase_receipt_item", ["sku_id"])


def downgrade() -> None:
    op.drop_index("ix_purchase_receipt_item_sku_id", table_name="purchase_receipt_item")
    op.drop_index("ix_pri_receipt", table_name="purchase_receipt_item")
    op.drop_table("purchase_receipt_item")
    op.drop_index("ix_purchase_receipt_warehouse_id", table_name="purchase_receipt")
    op.drop_index("ix_purchase_receipt_purchase_order_id", table_name="purchase_receipt")
    op.drop_table("purchase_receipt")
    op.drop_index("ix_purchase_order_item_sku_id", table_name="purchase_order_item")
    op.drop_table("purchase_order_item")
    op.drop_index("ix_purchase_order_warehouse_id", table_name="purchase_order")
    op.drop_index("ix_po_status_created", table_name="purchase_order")
    op.drop_index("ix_po_supplier_status", table_name="purchase_order")
    op.drop_table("purchase_order")

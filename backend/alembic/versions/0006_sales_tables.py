"""销售表迁移：销售订单、订单行。

Revision ID: 0006_sales_tables
Revises: 0005_purchase_tables
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006_sales_tables"
down_revision: str | None = "0005_purchase_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sales_order",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("so_no", sa.String(length=32), nullable=False),
        sa.Column("shop_id", sa.BigInteger(), nullable=False),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("platform_order_no", sa.String(length=64), nullable=True),
        sa.Column("receiver_name", sa.String(length=64), nullable=True),
        sa.Column("receiver_phone", sa.String(length=32), nullable=True),
        sa.Column("receiver_address", sa.String(length=255), nullable=True),
        sa.Column("remark", sa.String(length=255), nullable=True),
        sa.Column("total_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("total_qty", sa.Integer(), nullable=False),
        sa.Column("audited_at", sa.DateTime(), nullable=True),
        sa.Column("shipped_at", sa.DateTime(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(), nullable=True),
        sa.Column("logistics_company", sa.String(length=64), nullable=True),
        sa.Column("tracking_no", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("so_no"),
        sa.UniqueConstraint("platform_order_no"),
        sa.CheckConstraint("total_qty > 0", name="ck_so_total_qty_positive"),
    )
    op.create_index("ix_so_shop_status", "sales_order", ["shop_id", "status"])
    op.create_index("ix_so_status_created", "sales_order", ["status", "created_at"])
    op.create_index("ix_sales_order_warehouse_id", "sales_order", ["warehouse_id"])
    op.create_table(
        "sales_order_item",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("sales_order_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_code", sa.String(length=64), nullable=False),
        sa.Column("sku_name", sa.String(length=128), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(18, 4), nullable=False),
        sa.Column("returned_qty", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("sales_order_id", "sku_id", name="uq_so_item_so_sku"),
        sa.CheckConstraint("qty > 0", name="ck_so_item_qty_positive"),
        sa.CheckConstraint("returned_qty >= 0 AND returned_qty <= qty", name="ck_so_item_returned"),
    )
    op.create_index("ix_sales_order_item_sku_id", "sales_order_item", ["sku_id"])


def downgrade() -> None:
    op.drop_index("ix_sales_order_item_sku_id", table_name="sales_order_item")
    op.drop_table("sales_order_item")
    op.drop_index("ix_sales_order_warehouse_id", table_name="sales_order")
    op.drop_index("ix_so_status_created", table_name="sales_order")
    op.drop_index("ix_so_shop_status", table_name="sales_order")
    op.drop_table("sales_order")

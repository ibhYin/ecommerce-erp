"""售后表迁移：退货单、退货单行。

Revision ID: 0007_after_sale_tables
Revises: 0006_sales_tables
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007_after_sale_tables"
down_revision: str | None = "0006_sales_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "return_order",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("rt_no", sa.String(length=32), nullable=False),
        sa.Column("sales_order_id", sa.BigInteger(), nullable=False),
        sa.Column("shop_id", sa.BigInteger(), nullable=False),
        sa.Column("warehouse_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=255), nullable=False),
        sa.Column("refund_amount", sa.Numeric(18, 4), nullable=False),
        sa.Column("total_qty", sa.Integer(), nullable=False),
        sa.Column("approved_at", sa.DateTime(), nullable=True),
        sa.Column("received_at", sa.DateTime(), nullable=True),
        sa.Column("refunded_at", sa.DateTime(), nullable=True),
        sa.Column("closed_at", sa.DateTime(), nullable=True),
        sa.Column("rejected_at", sa.DateTime(), nullable=True),
        sa.Column("reject_reason", sa.String(length=255), nullable=True),
        sa.Column("remark", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("rt_no"),
        sa.CheckConstraint("total_qty > 0", name="ck_rt_total_qty_positive"),
    )
    op.create_index("ix_rt_status_created", "return_order", ["status", "created_at"])
    op.create_index("ix_return_order_sales_order_id", "return_order", ["sales_order_id"])
    op.create_index("ix_return_order_warehouse_id", "return_order", ["warehouse_id"])
    op.create_table(
        "return_order_item",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("return_order_id", sa.BigInteger(), nullable=False),
        sa.Column("sales_order_item_id", sa.BigInteger(), nullable=False),
        sa.Column("sku_id", sa.BigInteger(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("return_order_id", "sales_order_item_id", name="uq_rt_item_rt_so_item"),
        sa.CheckConstraint("qty > 0", name="ck_rt_item_qty_positive"),
    )
    op.create_index("ix_return_order_item_sku_id", "return_order_item", ["sku_id"])


def downgrade() -> None:
    op.drop_index("ix_return_order_item_sku_id", table_name="return_order_item")
    op.drop_table("return_order_item")
    op.drop_index("ix_return_order_warehouse_id", table_name="return_order")
    op.drop_index("ix_return_order_sales_order_id", table_name="return_order")
    op.drop_index("ix_rt_status_created", table_name="return_order")
    op.drop_table("return_order")

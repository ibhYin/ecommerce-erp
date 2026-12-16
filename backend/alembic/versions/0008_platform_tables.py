"""平台表迁移：模拟平台订单、拉单原始记录。

Revision ID: 0008_platform_tables
Revises: 0007_after_sale_tables
Create Date: 2026-12-17

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects.mysql import JSON

from alembic import op

revision: str = "0008_platform_tables"
down_revision: str | None = "0007_after_sale_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "mock_platform_order",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("shop_id", sa.BigInteger(), nullable=False),
        sa.Column("platform_order_no", sa.String(length=64), nullable=False),
        sa.Column("payload", JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("platform_order_no"),
    )
    op.create_index("ix_mpo_shop_status", "mock_platform_order", ["shop_id", "status"])
    op.create_table(
        "platform_order_raw",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("shop_id", sa.BigInteger(), nullable=False),
        sa.Column("platform_order_no", sa.String(length=64), nullable=False),
        sa.Column("payload", JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("sales_order_id", sa.BigInteger(), nullable=True),
        sa.Column("error_msg", sa.Text(), nullable=True),
        sa.Column("pulled_at", sa.DateTime(), nullable=True),
        sa.Column("imported_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("shop_id", "platform_order_no", name="uq_raw_shop_no"),
    )
    op.create_index("ix_raw_status", "platform_order_raw", ["status"])


def downgrade() -> None:
    op.drop_index("ix_raw_status", table_name="platform_order_raw")
    op.drop_table("platform_order_raw")
    op.drop_index("ix_mpo_shop_status", table_name="mock_platform_order")
    op.drop_table("mock_platform_order")

"""初始基线：空迁移。

业务表从 0002（系统表）开始建；本迁移只作为版本链的起点，
并保证「空库跑迁移」这条路径从一开始就被验证。

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-28

"""

from collections.abc import Sequence

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass

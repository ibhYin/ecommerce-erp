"""ORM 模型包：Alembic env.py 导入本包，确保所有模型注册到 Base.metadata。"""

from app.models import after_sale, enums, inventory, master, platform, purchase, sales, system  # noqa: F401

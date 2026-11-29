"""业务枚举：单据状态与库存流水业务类型。"""

from __future__ import annotations

import enum


class PurchaseOrderStatus(str, enum.Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    PARTIALLY_RECEIVED = "partially_received"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class SalesOrderStatus(str, enum.Enum):
    PENDING = "pending"
    AUDITED = "audited"
    SHIPPED = "shipped"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReturnOrderStatus(str, enum.Enum):
    APPLIED = "applied"
    APPROVED = "approved"
    RECEIVED = "received"
    REFUNDED = "refunded"
    CLOSED = "closed"
    REJECTED = "rejected"


class BizType(str, enum.Enum):
    """库存流水的业务类型（inventory_txn.biz_type）。"""

    PURCHASE_RECEIPT = "purchase_receipt"  # 采购收货入库
    SALES_LOCK = "sales_lock"  # 销售审核锁库
    SALES_RELEASE = "sales_release"  # 销售取消释放
    SALES_DEDUCT = "sales_deduct"  # 销售发货扣减
    RETURN_IN = "return_in"  # 售后收货回补

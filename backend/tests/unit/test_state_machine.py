"""单据状态机测试。"""

from __future__ import annotations

import pytest

from app.core.exceptions import InvalidTransitionError
from app.models.enums import PurchaseOrderStatus, ReturnOrderStatus, SalesOrderStatus
from app.utils.state_machine import TRANSITIONS, assert_transition, can_transition

_ENUM_BY_DOC = {
    "purchase_order": PurchaseOrderStatus,
    "sales_order": SalesOrderStatus,
    "return_order": ReturnOrderStatus,
}


def test_illegal_transition_raises():
    with pytest.raises(InvalidTransitionError):
        assert_transition("sales_order", "shipped", "pending")


def test_legal_transition_passes():
    assert can_transition("sales_order", "pending", "audited") is True


def test_every_target_status_is_known():
    """流转表里出现的每个状态（起点和目标）都必须是对应枚举的成员。"""
    for doc_type, table in TRANSITIONS.items():
        known = {e.value for e in _ENUM_BY_DOC[doc_type]}
        for current, targets in table.items():
            assert current in known, f"{doc_type} 流转表出现未知状态: {current}"
            for target in targets:
                assert target in known, f"{doc_type} 流转表出现未知状态: {target}"


def test_design_flows_present():
    """设计文档 §6.2 里列明的每条流转都必须在流转表中。"""
    expected = {
        "purchase_order": [
            ("draft", "submitted"),
            ("submitted", "approved"),
            ("approved", "partially_received"),
            ("approved", "completed"),
            ("partially_received", "partially_received"),
            ("partially_received", "completed"),
            ("draft", "cancelled"),
            ("submitted", "cancelled"),
            ("approved", "cancelled"),
        ],
        "sales_order": [
            ("pending", "audited"),
            ("audited", "shipped"),
            ("shipped", "completed"),
            ("pending", "cancelled"),
            ("audited", "cancelled"),
        ],
        "return_order": [
            ("applied", "approved"),
            ("applied", "rejected"),
            ("approved", "received"),
            ("approved", "rejected"),
            ("received", "refunded"),
            ("refunded", "closed"),
        ],
    }
    for doc_type, flows in expected.items():
        for current, target in flows:
            assert can_transition(doc_type, current, target), (
                f"{doc_type} 缺少流转 {current} -> {target}"
            )

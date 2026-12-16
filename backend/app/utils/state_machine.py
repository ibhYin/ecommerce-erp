"""单据状态机：三种单据的合法流转表与校验工具。

流转表是唯一事实来源（与设计文档 §6.2 一致）；退货单在 Phase 5 直接复用。
注意：本模块只负责「判断合法性」，实际流转必须用「带当前状态条件的 UPDATE」
完成（见各 service），保证并发下同一张单只有一个请求能改成功。
"""

from __future__ import annotations

from app.core.exceptions import InvalidTransitionError

# doc_type -> {当前状态: 允许的目标状态集合}
TRANSITIONS: dict[str, dict[str, set[str]]] = {
    "purchase_order": {
        "draft": {"submitted", "cancelled"},
        "submitted": {"approved", "cancelled"},
        "approved": {"partially_received", "completed", "cancelled"},
        "partially_received": {"partially_received", "completed"},
    },
    "sales_order": {
        "pending": {"audited", "cancelled"},
        "audited": {"shipped", "cancelled"},
        "shipped": {"completed"},
    },
    "return_order": {
        "applied": {"approved", "rejected"},
        "approved": {"received", "rejected"},
        "received": {"refunded"},
        "refunded": {"closed"},
    },
}


def can_transition(doc_type: str, current: str, target: str) -> bool:
    """判断流转是否合法；未知单据类型直接报错（配置问题要尽早暴露）。"""
    table = TRANSITIONS.get(doc_type)
    if table is None:
        raise ValueError(f"未知单据类型: {doc_type}")
    return target in table.get(current, ())


def assert_transition(doc_type: str, current: str, target: str) -> None:
    """流转不合法时抛 InvalidTransitionError（接口层转 409）。"""
    if not can_transition(doc_type, current, target):
        raise InvalidTransitionError(f"{doc_type} 不允许从 {current} 流转到 {target}")

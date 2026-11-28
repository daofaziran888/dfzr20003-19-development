"""工序更正单领域服务：手工艺师签发的工序更正依据。

收边更正只调整口头说明的表述时，画面动作不变；更正单是发放复录任务
凭证的唯一来源，且更正范围限定在目标片段所属工序。
"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ProcessCorrectionService(BaseModuleService):
    MODULE = "process_correction"
    ENTITY = "工序更正单"
    OPERATION_TERM = "签发更正"
    LIST_FIELDS = [
        "更正单编号", "卡片ID", "目标片段ID", "片段编号", "工序名称",
        "更正类型", "更正说明", "仅口头说明", "签发人", "关联更正单编号",
    ]
    REQUIRED_FIELDS = ["更正单编号", "卡片ID", "目标片段ID", "工序名称"]
    STATUS_ORDER = ["待发放", "已发放", "复录中", "已完成"]
    ACTION_RULES = {
        "发放复录": "已发放",
        "开始复录": "复录中",
        "完成更正": "已完成",
    }
    NEGATIVE_ACTIONS = []

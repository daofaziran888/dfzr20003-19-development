"""工序片段领域服务：技艺卡片工艺流程的可定位段落。

片段是复录筛选与精确替换的最小单位；更正只允许落在指定工序片段上，
同卡其余片段（如起针、纹样）不受收边更正影响。
"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ProcessSegmentService(BaseModuleService):
    MODULE = "process_segment"
    ENTITY = "工序片段"
    OPERATION_TERM = "登记片段"
    LIST_FIELDS = [
        "卡片ID", "技艺名称", "片段编号", "工序名称", "工序序号",
        "说明文本", "关联片段编号", "数字资源ID", "当前版本", "历史版本",
    ]
    REQUIRED_FIELDS = ["卡片ID", "片段编号", "工序名称"]
    STATUS_ORDER = ["现行", "待复录", "复录中", "已作废"]
    ACTION_RULES = {
        "标记待复录": "待复录",
        "开始复录": "复录中",
        "作废片段": "已作废",
    }
    NEGATIVE_ACTIONS = ["作废片段"]

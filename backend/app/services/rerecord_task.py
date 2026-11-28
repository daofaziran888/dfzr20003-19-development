"""复录任务领域服务：凭工序更正单向数字化采集员发放的可开工凭证。

任务凭证精确定位到某张技艺卡片的某个工序片段，采集员只能对该片段
开展复录；任务关闭后不再接收新片。
"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RerecordTaskService(BaseModuleService):
    MODULE = "rerecord_task"
    ENTITY = "复录任务"
    OPERATION_TERM = "发放任务"
    LIST_FIELDS = [
        "任务编号", "更正单ID", "卡片ID", "目标片段ID", "片段编号",
        "工序名称", "采集员", "关联任务编号", "验收候选数", "采用候选ID",
    ]
    REQUIRED_FIELDS = ["任务编号", "更正单ID", "卡片ID", "目标片段ID"]
    STATUS_ORDER = ["待领取", "复录中", "验收中", "已完成", "已关闭"]
    ACTION_RULES = {
        "发放任务": "待领取",
        "开始复录": "复录中",
        "送验候选": "验收中",
        "完成任务": "已完成",
        "关闭任务": "已关闭",
    }
    NEGATIVE_ACTIONS = []

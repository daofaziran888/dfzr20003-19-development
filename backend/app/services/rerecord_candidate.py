"""复录候选片领域服务：数字化采集凭复录任务凭证交付的指定段落新片。

同一任务、同一交付线路下，已确认的同段新片只能接收一次；补交线路可
再交一份候选。两份候选播放体验不同，均验收通过后只有实际采用的一份
发放给课程。
"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RerecordCandidateService(BaseModuleService):
    MODULE = "rerecord_candidate"
    ENTITY = "复录候选片"
    OPERATION_TERM = "提交新片"
    LIST_FIELDS = [
        "候选编号", "任务ID", "卡片ID", "片段ID", "片段编号", "工序名称",
        "交付线路", "数字资源ID", "片段编号清单", "工序清单",
        "口头说明", "播放体验", "采用版本",
    ]
    REQUIRED_FIELDS = ["候选编号", "任务ID", "卡片ID", "片段ID", "交付线路"]
    STATUS_ORDER = ["待验收", "验收通过", "验收驳回", "已采用"]
    ACTION_RULES = {
        "提交送验": "待验收",
        "验收通过": "验收通过",
        "验收驳回": "验收驳回",
        "采用入课": "已采用",
    }
    NEGATIVE_ACTIONS = ["验收驳回"]

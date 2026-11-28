"""课程发布领域服务：教程对外发布与片段版本发放。

复录新片尚未验收时，不得在已发布教程中显示成已替换；只有实际采用的
候选片才会进入新课程发布，历史发布数据保留可核对。
"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CourseReleaseService(BaseModuleService):
    MODULE = "course_release"
    ENTITY = "课程发布"
    OPERATION_TERM = "发布课程"
    LIST_FIELDS = [
        "发布编号", "卡片ID", "技艺名称", "课程名称", "生效片段版本",
        "说明快照", "采用候选ID", "历史发布编号",
    ]
    REQUIRED_FIELDS = ["发布编号", "卡片ID", "课程名称", "生效片段版本"]
    STATUS_ORDER = ["待发布", "已发布", "已撤回"]
    ACTION_RULES = {
        "发布课程": "已发布",
        "撤回发布": "已撤回",
    }
    NEGATIVE_ACTIONS = ["撤回发布"]

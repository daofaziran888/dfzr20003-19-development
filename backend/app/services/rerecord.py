"""技艺复录编排服务：把工序更正、复录任务、候选片验收与课程发放串成一条业务流。

规则对应（题干 → 代码约束）：
- R1 更正只涉及收边：替换只作用于目标片段，同卡起针/纹样片段不被作废或改写。
- R2 未验收不得显示为已替换：已发布课程的生效片段在候选验收采用前保持旧版本。
- R3 同线路只接收一次：同任务+同片段+同交付线路，已存在待验收/通过/采用的候选即拒绝。
- R4 两份候选均可验收：仅实际采用的一份进入新课程发布，另一份保留但不发放。
- R5 凭证精确：复录任务凭工序更正单发放，定位到卡片与唯一目标片段。
- R6 交付继承：新片只覆盖指定段落，其余仍可用片段随交付一并继承并列明工序与片段编号。
- R7 口头说明更正：仅口头说明表述变化时，原画面可配新说明，候选说明缺省取更正说明。
- R8 历史可核对：新课程发布不覆盖旧发布，上期教材的片段版本与说明快照保留。
"""
from __future__ import annotations

from typing import Any

from app.store import store

SEGMENT_TABLE = "process_segment"
CORRECTION_TABLE = "process_correction"
TASK_TABLE = "rerecord_task"
CANDIDATE_TABLE = "rerecord_candidate"
COURSE_TABLE = "course_release"

# 已被接收、不允许同线路再次提交的候选状态。
RECEIVED_CANDIDATE_STATUS = ("待验收", "验收通过", "已采用")
# 候选被确认接收（已验收）的状态。
CONFIRMED_CANDIDATE_STATUS = ("验收通过", "已采用")


def _next_id(table: str) -> int:
    return max((int(row.get("id", 0)) for row in store.rows(table)), default=0) + 1


def _fail(message: str) -> dict[str, Any]:
    return {"ok": False, "message": message}


def _card_name(card_id: int) -> str:
    card = store.find("skill_card", card_id)
    return card.get("技艺名称", "") if card else ""


def _segments_of_card(card_id: int) -> list[dict[str, Any]]:
    return [
        row for row in store.rows(SEGMENT_TABLE)
        if int(row.get("卡片ID", 0)) == card_id
    ]


def _inherited_segments(card_id: int, target_segment_id: int) -> list[dict[str, Any]]:
    """同卡其余仍可用（现行）片段：复录交付时随新片继承，不做任何作废处理。"""
    return [
        row for row in _segments_of_card(card_id)
        if int(row.get("id", 0)) != target_segment_id and row.get("status") == "现行"
    ]


# ── 1. 图谱筛选：按工艺流程文字找出需复录的片段 ─────────────────────

def filter_rerecord_segments(
    *, card_id: int | None = None, process_keyword: str | None = None
) -> dict[str, Any]:
    """在技艺图谱中筛出需复录的工序片段。

    命中条件：片段本身已被标记待复录/复录中，或存在尚未完成的工序更正单指向它。
    可选按卡片 ID 与工序名称关键字（如「收边」）过滤。
    """
    active_corrections = [
        row for row in store.rows(CORRECTION_TABLE) if row.get("status") != "已完成"
    ]
    targeted_ids = {int(row["目标片段ID"]) for row in active_corrections}

    matched: list[dict[str, Any]] = []
    for segment in store.rows(SEGMENT_TABLE):
        if card_id is not None and int(segment.get("卡片ID", 0)) != card_id:
            continue
        if process_keyword and process_keyword not in str(segment.get("工序名称", "")):
            continue
        needs = segment.get("status") in ("待复录", "复录中") or int(segment["id"]) in targeted_ids
        if needs:
            matched.append({
                "片段ID": segment["id"],
                "卡片ID": segment["卡片ID"],
                "技艺名称": segment.get("技艺名称", ""),
                "片段编号": segment.get("片段编号", ""),
                "工序名称": segment.get("工序名称", ""),
                "工序序号": segment.get("工序序号", ""),
                "当前版本": segment.get("当前版本", ""),
                "片段状态": segment.get("status", ""),
                "待办更正单": [
                    row.get("更正单编号")
                    for row in active_corrections
                    if int(row.get("目标片段ID", 0)) == int(segment["id"])
                ],
            })
    return {"ok": True, "total": len(matched), "items": matched}


# ── 2. 工序更正单签发 ─────────────────────────────────────────────

def issue_correction(
    *,
    card_id: int,
    target_segment_id: int,
    correction_type: str,
    explanation: str,
    issuer: str = "手工艺师",
    oral_only: bool = False,
) -> dict[str, Any]:
    """手工艺师签发工序更正单；更正范围严格限定在目标片段所属工序。"""
    card = store.find("skill_card", card_id)
    if card is None:
        return _fail(f"技艺卡片 {card_id} 不存在")
    segment = store.find(SEGMENT_TABLE, target_segment_id)
    if segment is None:
        return _fail(f"工序片段 {target_segment_id} 不存在")
    if int(segment.get("卡片ID", 0)) != card_id:
        return _fail("目标片段不属于该技艺卡片，不能签发更正单")
    if segment.get("status") == "已作废":
        return _fail("目标片段已作废，不能再签发更正单")

    correction = {
        "id": _next_id(CORRECTION_TABLE),
        "status": "待发放",
        "pending": True,
        "abnormal": False,
        "更正单编号": f"COR-{_next_id(CORRECTION_TABLE):04d}",
        "卡片ID": card_id,
        "目标片段ID": target_segment_id,
        "片段编号": segment.get("片段编号", ""),
        "工序名称": segment.get("工序名称", ""),
        "更正类型": correction_type,
        "更正说明": explanation,
        "仅口头说明": bool(oral_only),
        "签发人": issuer,
        "关联更正单编号": "",
    }
    store.rows(CORRECTION_TABLE).append(correction)

    # R1：只把目标片段标记为待复录，同卡其他片段保持现行。
    segment["status"] = "待复录"
    segment["pending"] = True
    return {
        "ok": True,
        "message": f"工序更正单 {correction['更正单编号']} 已签发，限定工序「{correction['工序名称']}」",
        "entry": correction,
    }


# ── 3. 凭更正单发放复录任务凭证 ───────────────────────────────────

def grant_rerecord_task(*, correction_id: int, collector: str) -> dict[str, Any]:
    """用工序更正单向数字化采集员发放可开始工作的复录任务凭证。"""
    correction = store.find(CORRECTION_TABLE, correction_id)
    if correction is None:
        return _fail(f"工序更正单 {correction_id} 不存在")
    if correction.get("status") != "待发放":
        return _fail(f"更正单当前状态为「{correction.get('status')}」，不能重复发放复录任务")
    segment = store.find(SEGMENT_TABLE, int(correction["目标片段ID"]))
    if segment is None:
        return _fail("更正单指向的工序片段不存在")

    task_id = _next_id(TASK_TABLE)
    task = {
        "id": task_id,
        "status": "待领取",
        "pending": True,
        "abnormal": False,
        "任务编号": f"RRT-{task_id:04d}",
        "更正单ID": correction_id,
        "卡片ID": correction["卡片ID"],
        "目标片段ID": correction["目标片段ID"],
        "片段编号": correction.get("片段编号", ""),
        "工序名称": correction.get("工序名称", ""),
        "采集员": collector,
        "关联任务编号": "",
        "验收候选数": 0,
        "采用候选ID": "",
    }
    store.rows(TASK_TABLE).append(task)

    correction["status"] = "已发放"
    correction["关联更正单编号"] = task["任务编号"]
    return {
        "ok": True,
        "message": f"复录任务凭证 {task['任务编号']} 已发放给采集员 {collector}，定位片段 {task['片段编号']}",
        "entry": task,
    }


def start_rerecord_task(task_id: int) -> dict[str, Any]:
    """采集员领取凭证并开始复录。"""
    task = store.find(TASK_TABLE, task_id)
    if task is None:
        return _fail(f"复录任务 {task_id} 不存在")
    if task.get("status") not in ("待领取",):
        return _fail(f"复录任务当前状态为「{task.get('status')}」，不能开始复录")
    task["status"] = "复录中"

    correction = store.find(CORRECTION_TABLE, int(task["更正单ID"]))
    if correction is not None and correction.get("status") == "已发放":
        correction["status"] = "复录中"
    segment = store.find(SEGMENT_TABLE, int(task["目标片段ID"]))
    if segment is not None:
        segment["status"] = "复录中"
    return {"ok": True, "message": f"复录任务 {task['任务编号']} 已开始", "entry": task}


# ── 4. 凭凭证交付指定段落新片（继承其余片段）──────────────────────

def submit_candidate(
    *,
    task_id: int,
    delivery_route: str,
    digitization_id: int | None = None,
    narration: str | None = None,
    playback_experience: str = "",
) -> dict[str, Any]:
    """数字化采集凭复录任务凭证交付新片。

    新片只覆盖任务指定片段，同卡其余现行片段作为继承片段一并交付；
    交付结果列明用到的工序与片段编号。
    """
    task = store.find(TASK_TABLE, task_id)
    if task is None:
        return _fail(f"复录任务 {task_id} 不存在")
    if task.get("status") in ("已关闭", "已完成"):
        return _fail(f"复录任务当前状态为「{task.get('status')}」，不再接收新片")
    segment = store.find(SEGMENT_TABLE, int(task["目标片段ID"]))
    if segment is None:
        return _fail("任务指向的工序片段不存在")
    correction = store.find(CORRECTION_TABLE, int(task["更正单ID"]))
    if correction is None:
        return _fail("任务关联的工序更正单不存在")

    # R3：同任务+同片段+同交付线路，已接收过的同段新片只能接收一次。
    for existing in store.rows(CANDIDATE_TABLE):
        same_line = (
            int(existing.get("任务ID", 0)) == task_id
            and int(existing.get("片段ID", 0)) == int(segment["id"])
            and existing.get("交付线路") == delivery_route
            and existing.get("status") in RECEIVED_CANDIDATE_STATUS
        )
        if same_line:
            return _fail(
                f"交付线路「{delivery_route}」已存在{existing.get('status')}的同段新片"
                f"（候选 {existing.get('候选编号')}），同线路已确认新片只能接收一次"
            )

    # R7：仅口头说明表述更正时，原画面可配新说明；未自带说明则取更正单的新表述。
    oral_text = narration or correction.get("更正说明", "")

    inherited = _inherited_segments(int(task["卡片ID"]), int(segment["id"]))
    candidate_id = _next_id(CANDIDATE_TABLE)
    segment_codes = [segment.get("片段编号", ""), *(row.get("片段编号", "") for row in inherited)]
    process_list = [segment.get("工序名称", ""), *(row.get("工序名称", "") for row in inherited)]
    candidate = {
        "id": candidate_id,
        "status": "待验收",
        "pending": True,
        "abnormal": False,
        "候选编号": f"RRC-{candidate_id:04d}",
        "任务ID": task_id,
        "卡片ID": task["卡片ID"],
        "片段ID": segment["id"],
        "片段编号": segment.get("片段编号", ""),
        "工序名称": segment.get("工序名称", ""),
        "交付线路": delivery_route,
        "数字资源ID": digitization_id if digitization_id is not None else segment.get("数字资源ID", ""),
        "片段编号清单": segment_codes,
        "工序清单": process_list,
        "口头说明": oral_text,
        "播放体验": playback_experience or "标准播放",
        "采用版本": "",
    }
    store.rows(CANDIDATE_TABLE).append(candidate)

    task["status"] = "验收中"
    task["验收候选数"] = sum(1 for row in store.rows(CANDIDATE_TABLE) if int(row.get("任务ID", 0)) == task_id)
    return {
        "ok": True,
        "message": f"候选片 {candidate['候选编号']} 已凭 {task['任务编号']} 送验",
        "entry": candidate,
        "交付明细": {
            "新片": {
                "片段编号": segment.get("片段编号", ""),
                "工序名称": segment.get("工序名称", ""),
                "数字资源ID": candidate["数字资源ID"],
                "口头说明": oral_text,
            },
            "继承片段": [
                {"片段编号": row.get("片段编号", ""), "工序名称": row.get("工序名称", ""),
                 "当前版本": row.get("当前版本", "")}
                for row in inherited
            ],
            "用到的工序": process_list,
            "片段编号": segment_codes,
        },
    }


# ── 5. 候选片验收 ────────────────────────────────────────────────

def review_candidate(*, candidate_id: int, approved: bool) -> dict[str, Any]:
    candidate = store.find(CANDIDATE_TABLE, candidate_id)
    if candidate is None:
        return _fail(f"复录候选片 {candidate_id} 不存在")
    if candidate.get("status") != "待验收":
        return _fail(f"候选片当前状态为「{candidate.get('status')}」，不能重复验收")
    candidate["status"] = "验收通过" if approved else "验收驳回"
    candidate["pending"] = not approved
    candidate["abnormal"] = not approved
    message = f"候选片 {candidate['候选编号']} 验收通过" if approved else f"候选片 {candidate['候选编号']} 已驳回"
    return {"ok": True, "message": message, "entry": candidate}


# ── 6. 采用候选：两份候选均验收后只发放实际采用的一份 ───────────────

def adopt_candidate(candidate_id: int) -> dict[str, Any]:
    candidate = store.find(CANDIDATE_TABLE, candidate_id)
    if candidate is None:
        return _fail(f"复录候选片 {candidate_id} 不存在")
    if candidate.get("status") != "验收通过":
        return _fail("只有验收通过的候选片才能采用入课")

    task = store.find(TASK_TABLE, int(candidate["任务ID"]))
    if task is None:
        return _fail("候选片关联的复录任务不存在")
    siblings = [
        row for row in store.rows(CANDIDATE_TABLE)
        if int(row.get("任务ID", 0)) == int(task["id"])
        and int(row.get("片段ID", 0)) == int(candidate["片段ID"])
    ]
    pending = [row for row in siblings if row.get("status") == "待验收"]
    if pending:
        return _fail(f"尚有 {len(pending)} 份候选片未完成验收，两份候选均验收后才能选用")
    if any(row.get("status") == "已采用" for row in siblings if int(row["id"]) != candidate_id):
        return _fail("该工序片段已有采用入课的候选片，不能重复采用")

    # R4：实际采用的一份标记已采用；其余通过的候选保留验收通过状态，不向课程发放。
    candidate["status"] = "已采用"
    candidate["pending"] = False
    old_version = ""
    segment = store.find(SEGMENT_TABLE, int(candidate["片段ID"]))
    if segment is not None:
        old_version = str(segment.get("当前版本", ""))
        next_version = f"V{int(old_version.lstrip('V') or 1) + 1}" if old_version.startswith("V") else "V2"
        # R1/R2：只更新目标片段的版本、资源与说明；同卡其他片段一行不动，
        # 已发布课程的生效片段仍保留旧版本，直到新课程发布才会出现新版本。
        segment["历史版本"] = old_version
        segment["当前版本"] = next_version
        segment["数字资源ID"] = candidate.get("数字资源ID", segment.get("数字资源ID", ""))
        segment["说明文本"] = candidate.get("口头说明", segment.get("说明文本", ""))
        segment["status"] = "现行"
        segment["pending"] = False
        candidate["采用版本"] = next_version

    task["status"] = "已完成"
    task["pending"] = False
    task["采用候选ID"] = candidate["id"]
    correction = store.find(CORRECTION_TABLE, int(task["更正单ID"]))
    if correction is not None:
        correction["status"] = "已完成"
        correction["pending"] = False
    return {
        "ok": True,
        "message": f"候选片 {candidate['候选编号']} 已采用入课，片段 {candidate['片段编号']} {old_version} → {candidate['采用版本']}",
        "entry": candidate,
        "未采用候选": [
            {"候选编号": row.get("候选编号"), "状态": row.get("status"), "播放体验": row.get("播放体验")}
            for row in siblings if int(row["id"]) != candidate_id
        ],
    }


# ── 7. 课程发布：只发放实际采用的那份 ─────────────────────────────

def publish_course(*, card_id: int, course_name: str) -> dict[str, Any]:
    card = store.find("skill_card", card_id)
    if card is None:
        return _fail(f"技艺卡片 {card_id} 不存在")
    segments = sorted(_segments_of_card(card_id), key=lambda row: int(row.get("工序序号", 0)))
    if not segments:
        return _fail("该技艺卡片尚无工序片段，不能发布课程")

    # R2：待验收/复录中的新片绝不能出现在发布内容里——生效版本直接取自片段现行版本，
    # 而片段现行版本只有在候选被采用后才会升级。已验收通过但未采用的候选是落选备选，
    # 不属于「尚未验收的在途片」，因此不计入在途清单，也不会进入生效版本。
    adopted = [
        row for row in store.rows(CANDIDATE_TABLE)
        if int(row.get("卡片ID", 0)) == card_id and row.get("status") == "已采用"
    ]
    in_flight = [
        row for row in store.rows(CANDIDATE_TABLE)
        if int(row.get("卡片ID", 0)) == card_id and row.get("status") == "待验收"
    ]
    effective = [f"{row.get('片段编号', '')}@{row.get('当前版本', '')}" for row in segments]
    prior = [
        row for row in store.rows(COURSE_TABLE)
        if int(row.get("卡片ID", 0)) == card_id and row.get("status") == "已发布"
    ]
    release_id = _next_id(COURSE_TABLE)
    release = {
        "id": release_id,
        "status": "已发布",
        "pending": False,
        "abnormal": False,
        "发布编号": f"CRS-{release_id:04d}",
        "卡片ID": card_id,
        "技艺名称": card.get("技艺名称", ""),
        "课程名称": course_name,
        "生效片段版本": ",".join(effective),
        "说明快照": "；".join(
            f"{row.get('工序名称', '')}({row.get('片段编号', '')}):{row.get('说明文本', '')}"
            for row in segments
        ),
        "采用候选ID": adopted[0]["id"] if adopted else "",
        # R8：记录上一版发布编号，旧发布行原样保留。
        "历史发布编号": prior[-1].get("发布编号", "") if prior else "",
    }
    store.rows(COURSE_TABLE).append(release)
    return {
        "ok": True,
        "message": f"课程 {release['发布编号']} 已发布，仅含已采用候选；在途候选 {len(in_flight)} 份未显示为替换",
        "entry": release,
        "在途未发放候选": [row.get("候选编号") for row in in_flight],
    }


# ── 8. 教材核对：可领收边片、说明、起针编号与历史数据 ───────────────

def verify_teaching_kit(card_id: int) -> dict[str, Any]:
    card = store.find("skill_card", card_id)
    if card is None:
        return _fail(f"技艺卡片 {card_id} 不存在")
    segments = _segments_of_card(card_id)
    edge_segments = [
        {
            "片段ID": row["id"],
            "片段编号": row.get("片段编号", ""),
            "工序名称": row.get("工序名称", ""),
            "说明文本": row.get("说明文本", ""),
            "当前版本": row.get("当前版本", ""),
            "历史版本": row.get("历史版本", ""),
            "数字资源ID": row.get("数字资源ID", ""),
            "状态": row.get("status", ""),
        }
        for row in segments if "收边" in str(row.get("工序名称", ""))
    ]
    start_rows = [row for row in segments if "起针" in str(row.get("工序名称", ""))]
    releases = [
        {
            "发布编号": row.get("发布编号", ""),
            "课程名称": row.get("课程名称", ""),
            "生效片段版本": row.get("生效片段版本", ""),
            "说明快照": row.get("说明快照", ""),
            "采用候选ID": row.get("采用候选ID", ""),
            "历史发布编号": row.get("历史发布编号", ""),
        }
        for row in store.rows(COURSE_TABLE)
        if int(row.get("卡片ID", 0)) == card_id
    ]
    return {
        "ok": True,
        "卡片ID": card_id,
        "技艺名称": card.get("技艺名称", ""),
        "可领收边片": edge_segments,
        "收边说明": [row["说明文本"] for row in edge_segments],
        "起针片段编号": [row.get("片段编号", "") for row in start_rows],
        "现行片段": [
            {"片段编号": row.get("片段编号", ""), "工序名称": row.get("工序名称", ""),
             "当前版本": row.get("当前版本", "")}
            for row in sorted(segments, key=lambda r: int(r.get("工序序号", 0)))
        ],
        "历史发布": releases,
        "历史数据可核对": len(releases) >= 1,
    }


def rerecord_overview() -> dict[str, Any]:
    """复录工作台看板：各张表的数量与关键状态计数。"""
    def count(table: str, status: str | None = None) -> int:
        rows = store.rows(table)
        return sum(1 for row in rows if status is None or row.get("status") == status)

    return {
        "ok": True,
        "cards": [
            {"label": "工序片段", "value": count(SEGMENT_TABLE)},
            {"label": "待复录片段", "value": count(SEGMENT_TABLE, "待复录") + count(SEGMENT_TABLE, "复录中")},
            {"label": "工序更正单", "value": count(CORRECTION_TABLE)},
            {"label": "复录任务", "value": count(TASK_TABLE)},
            {"label": "候选片", "value": count(CANDIDATE_TABLE)},
            {"label": "待验收候选", "value": count(CANDIDATE_TABLE, "待验收")},
            {"label": "课程发布", "value": count(COURSE_TABLE)},
        ],
    }

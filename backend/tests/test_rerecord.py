"""技艺复录业务流测试：覆盖工序更正单 → 复录任务凭证 → 候选片验收 → 课程发放全链路。

题干中的每条业务规则都有对应断言；每个用例先重置内存仓库，保证互不污染。
"""
from __future__ import annotations

import pytest

from app.services import rerecord
from app.store import store


CARD_ID = 1
EDGE_SEGMENT_ID = 3          # SEG-03 收边
START_SEGMENT_ID = 1         # SEG-01 起针
PATTERN_SEGMENT_ID = 2       # SEG-02 纹样


@pytest.fixture(autouse=True)
def reset_store():
    store.reset()
    yield


def _issue_oral_correction(card_id: int = CARD_ID, segment_id: int = EDGE_SEGMENT_ID):
    """默认签发「只改口头说明表述」的收边更正单。"""
    return rerecord.issue_correction(
        card_id=card_id,
        target_segment_id=segment_id,
        correction_type="口头说明表述",
        explanation="收边讲解改为：针脚收在布纹内侧，画面动作不变",
        oral_only=True,
    )


def _grant_and_start(collector: str = "采集员甲"):
    result = _issue_oral_correction()
    correction_id = result["entry"]["id"]
    granted = rerecord.grant_rerecord_task(correction_id=correction_id, collector=collector)
    task_id = granted["entry"]["id"]
    rerecord.start_rerecord_task(task_id)
    return correction_id, task_id


class TestCorrectionScoping:
    """规则：更正只涉及收边时，不能把同卡的起针和纹样片段一起作废。"""

    def test_correction_marks_only_target_segment(self):
        result = _issue_oral_correction()
        assert result["ok"] is True
        assert store.find("process_segment", EDGE_SEGMENT_ID)["status"] == "待复录"
        # 同卡其他片段保持现行，未被作废或改写。
        assert store.find("process_segment", START_SEGMENT_ID)["status"] == "现行"
        assert store.find("process_segment", PATTERN_SEGMENT_ID)["status"] == "现行"

    def test_correction_rejects_segment_of_other_card(self):
        result = rerecord.issue_correction(
            card_id=2, target_segment_id=EDGE_SEGMENT_ID,
            correction_type="口头说明表述", explanation="跨卡更正应被拒绝",
        )
        assert result["ok"] is False
        assert "不属于该技艺卡片" in result["message"]


class TestTaskVoucher:
    """规则：用工序更正单给采集员发放可开始工作的复录任务凭证。"""

    def test_grant_task_from_correction(self):
        correction = _issue_oral_correction()["entry"]
        result = rerecord.grant_rerecord_task(
            correction_id=correction["id"], collector="采集员甲")
        assert result["ok"] is True
        task = result["entry"]
        assert task["目标片段ID"] == EDGE_SEGMENT_ID
        assert task["片段编号"] == "SEG-03"
        assert task["采集员"] == "采集员甲"
        # 更正单被标记已发放且回写任务编号。
        assert store.find("process_correction", correction["id"])["status"] == "已发放"

    def test_correction_can_only_grant_once(self):
        correction = _issue_oral_correction()["entry"]
        first = rerecord.grant_rerecord_task(correction_id=correction["id"], collector="甲")
        assert first["ok"] is True
        second = rerecord.grant_rerecord_task(correction_id=correction["id"], collector="乙")
        assert second["ok"] is False
        assert "不能重复发放" in second["message"]


class TestCandidateDelivery:
    """规则：凭凭证交付指定段落新片并继承其余仍可用段落，交付结果列出工序与片段编号。"""

    def test_delivery_inherits_other_segments(self):
        _, task_id = _grant_and_start()
        result = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路",
            digitization_id=10, playback_experience="标准节奏")
        assert result["ok"] is True
        detail = result["交付明细"]
        assert detail["新片"]["片段编号"] == "SEG-03"
        inherited_codes = {item["片段编号"] for item in detail["继承片段"]}
        # 起针、纹样仍可用并被继承，收边不重复出现在继承列表。
        assert inherited_codes == {"SEG-01", "SEG-02"}
        assert detail["片段编号"] == ["SEG-03", "SEG-01", "SEG-02"]
        assert set(detail["用到的工序"]) == {"收边", "起针", "纹样"}

    def test_oral_correction_keeps_old_footage_with_new_narration(self):
        """只改口头说明表述：按原指令送验的收边画面能配新说明。"""
        _, task_id = _grant_and_start()
        edge = store.find("process_segment", EDGE_SEGMENT_ID)
        original_resource = edge["数字资源ID"]
        result = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路")
        candidate = result["entry"]
        # 未自带新资源时沿用原画面资源，口头说明缺省取更正单的新表述。
        assert candidate["数字资源ID"] == original_resource
        assert candidate["口头说明"].startswith("收边讲解改为")


class TestSingleReceivePerRoute:
    """规则：提交与补交线路相同时，已确认的同段新片只能接收一次。"""

    def test_same_route_duplicate_rejected(self):
        _, task_id = _grant_and_start()
        first = rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")
        assert first["ok"] is True
        second = rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")
        assert second["ok"] is False
        assert "只能接收一次" in second["message"]

    def test_makeup_route_accepts_second_candidate(self):
        """补交线路不同，可再交一份；两份候选播放体验不同。"""
        _, task_id = _grant_and_start()
        first = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路", playback_experience="标准节奏")
        second = rerecord.submit_candidate(
            task_id=task_id, delivery_route="补交线路", playback_experience="慢放讲解")
        assert first["ok"] is True and second["ok"] is True
        candidates = [c for c in store.rows("rerecord_candidate") if c["任务ID"] == task_id]
        assert len(candidates) == 2
        assert candidates[0]["播放体验"] != candidates[1]["播放体验"]

    def test_confirmed_candidate_still_blocks_same_route(self):
        _, task_id = _grant_and_start()
        first = rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")
        rerecord.review_candidate(candidate_id=first["entry"]["id"], approved=True)
        # 已确认（验收通过）后再走同线路补交仍被拒绝。
        again = rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")
        assert again["ok"] is False
        assert "只能接收一次" in again["message"]


class TestReviewAndAdoption:
    """规则：两份候选均验收后，只向课程发放实际采用的那份。"""

    def _two_approved_candidates(self):
        _, task_id = _grant_and_start()
        c1 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路",
            digitization_id=10, playback_experience="标准节奏")["entry"]
        c2 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="补交线路",
            digitization_id=11, playback_experience="慢放讲解")["entry"]
        for candidate in (c1, c2):
            assert rerecord.review_candidate(candidate_id=candidate["id"], approved=True)["ok"]
        return task_id, c1, c2

    def test_adopt_blocked_until_both_reviewed(self):
        _, task_id = _grant_and_start()
        c1 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路", playback_experience="标准节奏")["entry"]
        c2 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="补交线路", playback_experience="慢放讲解")["entry"]
        rerecord.review_candidate(candidate_id=c1["id"], approved=True)
        blocked = rerecord.adopt_candidate(c1["id"])
        assert blocked["ok"] is False
        assert "两份候选均验收" in blocked["message"]
        # 另一份验收后才允许采用。
        rerecord.review_candidate(candidate_id=c2["id"], approved=True)
        assert rerecord.adopt_candidate(c1["id"])["ok"] is True

    def test_only_adopted_candidate_promotes_segment(self):
        _, c1, c2 = self._two_approved_candidates()
        result = rerecord.adopt_candidate(c1["id"])
        assert result["ok"] is True
        edge = store.find("process_segment", EDGE_SEGMENT_ID)
        assert edge["当前版本"] == "V2"          # V1 → V2
        assert edge["历史版本"] == "V1"
        assert edge["数字资源ID"] == 10          # 采用的是 c1 的资源
        # 起针、纹样版本与资源原样保留。
        assert store.find("process_segment", START_SEGMENT_ID)["当前版本"] == "V1"
        assert store.find("process_segment", PATTERN_SEGMENT_ID)["当前版本"] == "V1"
        # 未采用的另一份候选保留验收通过状态，不标记已采用。
        assert store.find("rerecord_candidate", c2["id"])["status"] == "验收通过"
        assert store.find("rerecord_candidate", c1["id"])["status"] == "已采用"
        not_adopted = {item["候选编号"] for item in result["未采用候选"]}
        assert c2["候选编号"] in not_adopted

    def test_cannot_adopt_twice(self):
        _, c1, c2 = self._two_approved_candidates()
        rerecord.adopt_candidate(c1["id"])
        again = rerecord.adopt_candidate(c2["id"])
        assert again["ok"] is False
        assert "已有采用入课" in again["message"]

    def test_rejected_candidate_not_adoptable(self):
        _, task_id = _grant_and_start()
        c1 = rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")["entry"]
        rerecord.review_candidate(candidate_id=c1["id"], approved=False)
        assert rerecord.adopt_candidate(c1["id"])["ok"] is False


class TestCourseReleaseGuard:
    """规则：新片尚未验收时，不得在已发布教程中显示成已替换。"""

    def test_pending_candidate_not_shown_as_replaced(self):
        _, task_id = _grant_and_start()
        rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")
        release = rerecord.publish_course(card_id=CARD_ID, course_name="苗绣教程（在途版）")
        assert release["ok"] is True
        # 收边仍是 V1，未验收新片没有出现在生效片段里。
        assert "SEG-03@V1" in release["entry"]["生效片段版本"]
        assert "SEG-03@V2" not in release["entry"]["生效片段版本"]
        assert release["在途未发放候选"]

    def test_course_after_adoption_only_contains_adopted_version(self):
        _, task_id = _grant_and_start()
        c1 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路",
            digitization_id=10, playback_experience="标准节奏")["entry"]
        c2 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="补交线路",
            digitization_id=11, playback_experience="慢放讲解")["entry"]
        rerecord.review_candidate(candidate_id=c1["id"], approved=True)
        rerecord.review_candidate(candidate_id=c2["id"], approved=True)
        rerecord.adopt_candidate(c1["id"])
        release = rerecord.publish_course(card_id=CARD_ID, course_name="苗绣教程（新版）")
        versions = release["entry"]["生效片段版本"]
        assert "SEG-03@V2" in versions
        assert "SEG-01@V1" in versions and "SEG-02@V1" in versions
        assert release["entry"]["采用候选ID"] == c1["id"]
        assert release["在途未发放候选"] == []


class TestHistoryAndTeachingKit:
    """规则：核对可领收边片、说明和起针编号，确认上期教材的历史数据仍可核对。"""

    def test_history_release_preserved_after_new_publication(self):
        before = {row["发布编号"] for row in store.rows("course_release")}
        _, task_id = _grant_and_start()
        c1 = rerecord.submit_candidate(task_id=task_id, delivery_route="正式提交线路")["entry"]
        c2 = rerecord.submit_candidate(task_id=task_id, delivery_route="补交线路")["entry"]
        rerecord.review_candidate(candidate_id=c1["id"], approved=True)
        rerecord.review_candidate(candidate_id=c2["id"], approved=True)
        rerecord.adopt_candidate(c1["id"])
        rerecord.publish_course(card_id=CARD_ID, course_name="苗绣教程（新版）")

        releases = store.rows("course_release")
        assert len(releases) == 2
        # 上期教材原样保留，新发布回指历史发布编号。
        assert "CRS-0001" in before
        old = next(row for row in releases if row["发布编号"] == "CRS-0001")
        new = next(row for row in releases if row["发布编号"] != "CRS-0001")
        assert old["生效片段版本"] == "SEG-01@V1,SEG-02@V1,SEG-03@V1"
        assert new["历史发布编号"] == "CRS-0001"

    def test_teaching_kit_lists_edge_narration_and_start_code(self):
        _, task_id = _grant_and_start()
        c1 = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路",
            digitization_id=10, narration="收边新讲解：收在布纹内侧")["entry"]
        c2 = rerecord.submit_candidate(task_id=task_id, delivery_route="补交线路")["entry"]
        rerecord.review_candidate(candidate_id=c1["id"], approved=True)
        rerecord.review_candidate(candidate_id=c2["id"], approved=True)
        rerecord.adopt_candidate(c1["id"])
        rerecord.publish_course(card_id=CARD_ID, course_name="苗绣教程（新版）")

        kit = rerecord.verify_teaching_kit(CARD_ID)
        assert kit["ok"] is True
        assert kit["起针片段编号"] == ["SEG-01"]
        edge = kit["可领收边片"][0]
        assert edge["片段编号"] == "SEG-03"
        assert edge["当前版本"] == "V2"
        assert edge["历史版本"] == "V1"
        assert "收边新讲解" in kit["收边说明"][0]
        assert kit["历史数据可核对"] is True
        assert len(kit["历史发布"]) == 2


class TestRerecordFiltering:
    """规则：在图谱筛出需复录的收边段，并向数字化采集发出送验请求。"""

    def test_filter_finds_edge_segment_by_process_keyword(self):
        _issue_oral_correction()
        result = rerecord.filter_rerecord_segments(
            card_id=CARD_ID, process_keyword="收边")
        assert result["ok"] is True
        assert result["total"] == 1
        item = result["items"][0]
        assert item["片段编号"] == "SEG-03"
        assert "COR-" in item["待办更正单"][0]

    def test_filter_excludes_unaffected_processes(self):
        _issue_oral_correction()
        result = rerecord.filter_rerecord_segments(
            card_id=CARD_ID, process_keyword="起针")
        assert result["total"] == 0

    def test_full_flow_creates_review_request(self):
        """端到端：筛选收边段 → 更正 → 凭证 → 送验请求落到待验收候选。"""
        filtered = rerecord.filter_rerecord_segments(
            card_id=CARD_ID, process_keyword="收边")
        segment_id = filtered["items"][0]["片段ID"]
        correction = rerecord.issue_correction(
            card_id=CARD_ID, target_segment_id=segment_id,
            correction_type="口头说明表述", explanation="收边表述更正", oral_only=True)
        granted = rerecord.grant_rerecord_task(
            correction_id=correction["entry"]["id"], collector="采集员乙")
        task_id = granted["entry"]["id"]
        rerecord.start_rerecord_task(task_id)
        delivery = rerecord.submit_candidate(
            task_id=task_id, delivery_route="正式提交线路", digitization_id=12)
        candidate = delivery["entry"]
        assert candidate["status"] == "待验收"
        assert store.find("rerecord_task", task_id)["status"] == "验收中"
        review = rerecord.review_candidate(candidate_id=candidate["id"], approved=True)
        assert review["entry"]["status"] == "验收通过"

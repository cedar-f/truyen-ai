"""Run a consecutive chapter range, publishing content ahead of production."""
from __future__ import annotations

from collections import deque
from threading import Lock

from .store import StoryError, digest, read_json, write_json
from .studio_flow import IMAGE_ACTIONS, cluster_phase_nodes, text


class StudioClusters:
    def __init__(self, studio):
        self.studio = studio
        self.jobs = studio.jobs
        self.production = Lock()

    def folder(self, story):
        return self.studio._story(story) / "studio" / "clusters"

    def list(self, story):
        folder = self.folder(story)
        with self.jobs.lock:
            active = {row["id"]: self.jobs.get(row["id"]) for row in self.jobs.running()
                      if row["story"] == story and row["kind"] == "cluster"}
            by_range = {(row["firstChapter"], row["lastChapter"]): row for row in active.values()}
            for path in folder.glob("*.json"):
                saved = read_json(path)
                key = saved["firstChapter"], saved["lastChapter"]
                if key not in by_range:
                    if saved["state"] in {"queued", "running"}:
                        saved = {**saved, "state": "interrupted", "message": "Có thể tiếp tục từ phần đã lưu."}
                    by_range[key] = saved
        return sorted(by_range.values(), key=lambda row: row["started"], reverse=True)

    def start(self, story, body):
        folder = self.folder(story)
        content_only = body.get("contentOnly", False)
        if type(content_only) is not bool:
            raise StoryError("Chọn phạm vi chạy cụm hợp lệ.")
        first, last = body.get("firstChapter"), body.get("lastChapter")
        if type(first) is not int or type(last) is not int or not 1 <= first <= last:
            raise StoryError("Chọn khoảng chương liên tiếp hợp lệ.")
        chapters = {row["number"] for row in self.studio.store.chapters(story)}
        selected = sorted(number for number in chapters if first <= number <= last)
        if len(selected) != last - first + 1:
            expected = first
            for number in selected:
                if number != expected:
                    break
                expected += 1
            raise StoryError(f"Thiếu văn bản Chương {expected} trong khoảng đã chọn.")
        sources = {number: self.studio.chapter(story, number).source() for number in selected}
        missing = next((number for number, source in sources.items() if not source.strip()), None)
        if missing is not None:
            raise StoryError(f"Thiếu văn bản Chương {missing} trong khoảng đã chọn.")
        revisions = {number: digest(source) for number, source in sources.items()}
        instruction = text(body.get("instruction", ""), 10000, "Yêu cầu")
        automation = self.studio.automation(story)
        for field, low, high, label in (("timeoutMinutes", 1, 1440, "Timeout"), ("impactLimit", 0, 10, "Ngưỡng ảnh hưởng")):
            value = body.get(field, automation[field])
            if type(value) is not int or not low <= value <= high:
                raise StoryError(f"{label} cần là số nguyên từ {low} đến {high}.")
            automation[field] = value
        summary = folder / f"{first}-{last}.json"

        def perform(job):
            self._run(story, selected, revisions, automation, instruction, job, summary,
                      content_only=content_only)

        with self.jobs.lock:
            for row in self.jobs.running():
                if row["story"] != story:
                    continue
                if row["kind"] == "cluster" and first <= row["lastChapter"] and last >= row["firstChapter"]:
                    raise StoryError("Khoảng chương đã nằm trong một cụm đang chạy.")
                if row["kind"] == "cluster" and row["lastChapter"] < first:
                    earlier = self.jobs.get(row["id"])
                    if earlier.get("phase") in {None, "content"}:
                        raise StoryError("Chờ cụm trước công bố nội dung để cụm sau có dữ kiện nối mạch.")
                if row["kind"] == "flow" and "parentJob" not in row:
                    raise StoryError("Chờ lượt chạy từng chương hoặc hủy lượt đó trước khi chạy cụm.")
            write_json(self.studio._story(story) / "studio" / "automation.json", automation)
            return self.jobs.start(story, first, "cluster", perform, scope="1", summary=summary, cluster_end=last)

    def _run(self, story, chapters, revisions, automation, instruction, job, summary, *, content_only=False):
        progress = {number: {"chapter": number, "content": "queued", "production": "queued",
                             "visual-prep": "queued", "images": "queued"} for number in chapters}

        def publish(phase, number=None, child=None, *, focus=True):
            if child is not None:
                field = "production" if phase == "export" else phase
                progress[number] = {**progress[number], field: child["state"], "currentJob": child["id"],
                                    "message": child["message"], "step": child["step"]}
                if phase == "images":
                    progress[number]["imageProgress"] = child.get("value")
            location = {"phase": phase, "currentChapter": number} if focus else {}
            job.update(**location, chapters=list(progress.values()), automation=automation,
                       instruction=instruction, sourceRevisions=revisions, contentOnly=content_only)
            write_json(summary, self.jobs.get(job.id))

        def start(number, phase):
            run = self.studio.chapter(story, number)
            if digest(run.source()) != revisions[number]:
                raise StoryError(f"Văn bản Chương {number} đã đổi. Mở lại Run ALL để tiếp tục.")
            return self.studio.start_flow(
                story, number, {**automation, "autoAll": True, "instruction": instruction, "contentOnly": content_only},
                cluster_job=job, phase=phase, expected_source=revisions[number],
            )

        def run_phase(phase):
            for number in chapters:
                job.checkpoint()
                publish(phase, number)
                try:
                    child = start(number, phase)
                except StoryError as exc:
                    job.update(state="waiting", message=str(exc))
                    return False
                publish(phase, number, child)
                result = self.jobs.wait_for(child["id"], job)
                publish(phase, number, result)
                if result["state"] != "done":
                    job.update(state=result["state"], message=result["message"])
                    return False
            return True

        if not run_phase("content"):
            return
        if content_only:
            publish("content-complete")
            return
        publish("queued-production")
        # A second range can publish its script while the production lane is busy.
        while not self.production.acquire(timeout=0.2):
            job.checkpoint()
        try:
            flow = self.studio._flows(story)["2"]
            image_ids = cluster_phase_nodes(flow, "images")
            split = all(node["id"] in image_ids for node in flow["nodes"] if node["action"] in IMAGE_ACTIONS)
            if split and not self.studio.router_config.enabled:
                self._run_visual_queue(chapters, job, start, publish, progress)
            elif run_phase("production"):
                publish("complete")
        finally:
            self.production.release()

    def _run_visual_queue(self, chapters, job, start, publish, progress):
        ready = []
        pending_exports = deque()
        exports = None
        active = {}
        issues = []

        def launch(number, phase, *, focus=True):
            child = start(number, phase)
            active[child["id"]] = number
            publish(phase, number, child, focus=focus)
            return child["id"]

        def complete(number, phase, child, *, focus=True):
            active.pop(child["id"])
            passed = child["state"] == "done"
            if not passed:
                progress[number]["production"] = child["state"]
                issues.append((number, child))
            publish(phase, number, child, focus=focus)
            return passed

        def pump_exports(*, focus=False):
            nonlocal exports
            if exports:
                number, key = exports
                result = self.jobs.get(key)
                if result["ended"] is not None:
                    complete(number, "export", result, focus=focus)
                    exports = None
            while not exports and pending_exports:
                number = pending_exports.popleft()
                try:
                    exports = number, launch(number, "export", focus=focus)
                except StoryError as exc:
                    mark_error(number, "export", exc, focus=focus)

        def wait(key, number, phase):
            last_progress = None
            while True:
                job.checkpoint()
                if phase == "images":
                    pump_exports()
                result = self.jobs.get(key)
                if result["ended"] is not None:
                    return result
                if phase == "images" and result.get("value") != last_progress:
                    last_progress = result["value"]
                    publish(phase, number, result)
                with self.jobs.lock:
                    self.jobs.lock.wait_for(lambda: self.jobs.get(key)["ended"] is not None or job.cancel.is_set(),
                                            timeout=.35)

        def mark_error(number, phase, exc, *, focus=True):
            child = {"state": "waiting", "id": "", "message": str(exc), "step": ""}
            progress[number]["production"] = child["state"]
            issues.append((number, child))
            publish(phase, number, child, focus=focus)

        try:
            for number in chapters:
                job.checkpoint()
                try:
                    key = launch(number, "visual-prep")
                except StoryError as exc:
                    mark_error(number, "visual-prep", exc)
                    continue
                if complete(number, "visual-prep", wait(key, number, "visual-prep")):
                    ready.append(number)
            for number in ready:
                job.checkpoint()
                try:
                    key = launch(number, "images")
                except StoryError as exc:
                    mark_error(number, "images", exc)
                    continue
                if complete(number, "images", wait(key, number, "images")):
                    pending_exports.append(number)
                    pump_exports()
            while pending_exports or exports:
                job.checkpoint()
                publish("export", exports[0] if exports else pending_exports[0])
                pump_exports(focus=True)
                if exports:
                    self.jobs.wait_for(exports[1], job)
        finally:
            for key, number in active.items():
                if self.jobs.get(key)["ended"] is None:
                    self.jobs.control(job.data["story"], number, key, "cancel")
            with self.jobs.lock:
                self.jobs.lock.wait_for(lambda: all(self.jobs.get(key)["ended"] is not None for key in active),
                                        timeout=30)
        if issues:
            number, result = next((issue for issue in issues if issue[1]["state"] == "error"), issues[0])
            job.update(state=result["state"], message=f"Chương {number} · {result['message']}")
            publish("review", number)
        else:
            publish("complete")

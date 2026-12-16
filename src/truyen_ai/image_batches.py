"""Schedule only images whose in-batch references have settled."""
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from graphlib import CycleError, TopologicalSorter
from threading import BoundedSemaphore

from .store import StoryError


IMAGE_WORKERS = 5


class _BatchStopped(Exception):
    """Another request failed while this worker was waiting for a slot."""


def image_dependencies(plan, items):
    """Match the previous-frame, base-set and sample reads in image_request."""
    tags = {item["id"] for item in items}
    before = {tag: set() for tag in tags}
    for group in plan.get("scene_groups", {}).values():
        members = group["shots"]
        if group.get("previous") in tags and members and members[0] in tags:
            before[members[0]].add(group["previous"])
        for previous, tag in zip(members, members[1:]):
            if previous in tags and tag in tags:
                before[tag].add(previous)
    continuity = plan.get("continuity",{})
    for item in items:
        deps = before[item["id"]]
        deps.update(e["id"] for e in continuity.get("edges",{}).get(item["id"],[])
                    if e["chapter"]==continuity.get("chapter") and e["id"] in tags)
        if not item.get("base") and item.get("base_id") in tags:
            deps.add(item["base_id"])
        deps.update(f"ref-{key}" for key in item.get("references", []) if f"ref-{key}" in tags)
        if item.get("group"):
            background = plan["scene_groups"][item["group"]]["background"]
            view = plan["scene_groups"][item["group"]].get("view_map",{}).get(item["id"])
            deps.update(t for t in (background,view) if t in tags)
    return {item["id"]: before[item["id"]] for item in items}


def first_use_order(plan, dependencies):
    """Prioritize the earliest illustrated moment and its inputs among ready jobs."""
    order = {}
    def mark(tag, rank):
        if tag in order:
            return
        order[tag] = rank
        for dep in dependencies.get(tag, ()):
            mark(dep, rank)
    for rank, scene in enumerate(plan.get("scenes", [])):
        mark(scene["scene_id"], rank)
    return order


class ImageBatches:
    """Share the two network budgets across all projects in this Studio."""
    def __init__(self):
        self.slots = {stage: BoundedSemaphore(IMAGE_WORKERS) for stage in ("generating", "reviewing")}

    @contextmanager
    def stage(self, job, tag, stage):
        slot = self.slots[stage]
        while not slot.acquire(timeout=.25):
            job.checkpoint()
            with job.lock:
                value = job.data.get("value")
                if isinstance(value, dict) and value.get("failed"):
                    raise _BatchStopped
        try:
            job.checkpoint()
            if job.data.get("previewOnly") or job.data.get("passageOnly"):
                job.checkpoint(between_sections=True)
            with job.lock:
                progress = job.data.get("value")
                if isinstance(progress, dict) and stage in progress:
                    if progress.get("failed"):
                        raise _BatchStopped
                    progress[stage].append(tag)
                    progress["current"] = tag
                    job.changed_locked()
                else:
                    progress = None
            try:
                yield
            except Exception:
                # Close the queue before handing the slot to another paid request.
                if progress is not None:
                    with job.lock:
                        progress.setdefault("failed", tag)
                raise
            finally:
                if progress is not None:
                    with job.lock:
                        progress[stage].remove(tag)
                        active = progress["generating"] + progress["reviewing"]
                        progress["current"] = active[0] if active else ""
                        job.changed_locked()
        finally:
            slot.release()

    def run(self, job, node, plan, items, operation, work, *, followups=(), changed=None):
        """Release a successor only after generation, QA and any rollback finish."""
        extra = {item["id"] for item in followups}
        dependencies = image_dependencies(plan, [*items, *followups])
        priority = first_use_order(plan, dependencies) if plan.get("direction") else {}
        graph = TopologicalSorter(dependencies)
        try:
            graph.prepare()
        except CycleError as exc:
            raise StoryError("Các ảnh tham chiếu lẫn nhau. Kiểm tra lại thứ tự ảnh.") from exc
        ready = deque(graph.get_ready())
        progress = dict(type="image", operation=operation, total=len(items), completed=0, current="",
                        generating=[], reviewing=[])
        job.update(value=progress)

        def execute(tag):
            with job.at_step("2", node["id"]):
                job.checkpoint()
                try:
                    return work(tag)
                except Exception:
                    with job.lock:
                        progress.setdefault("failed", tag)
                    raise

        # A worker waiting for QA need not occupy a generation slot.
        pending = {}
        holds = []
        failed = None
        workers = min(len(items), 2 * IMAGE_WORKERS)
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="studio-image") as pool:
            while ready or pending:
                if priority:
                    ready = deque(sorted(ready, key=lambda tag: priority.get(tag, float("inf"))))
                while ready and len(pending) < workers and not failed and not progress.get("failed"):
                    job.checkpoint()
                    if job.data.get("previewOnly") or job.data.get("passageOnly"):
                        job.checkpoint(between_sections=True)
                    tag = ready.popleft()
                    if tag in extra:
                        if not changed(tag):
                            graph.done(tag)
                            ready.extend(graph.get_ready())
                            continue
                        with job.lock:
                            progress["total"] += 1
                            job.changed_locked()
                        job.log(f"Tham chiếu vừa thay đổi · Kiểm định thêm {tag}.")
                    pending[pool.submit(execute, tag)] = tag
                if not pending:
                    break
                finished, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in finished:
                    tag = pending.pop(future)
                    try:
                        hold = future.result()
                    except _BatchStopped:
                        continue
                    except Exception as exc:
                        if not failed or tag == progress.get("failed"):
                            failed = (tag, exc)
                        continue
                    if hold:
                        # Leave dependent work blocked, other branches can still finish.
                        holds.append(hold)
                        continue
                    graph.done(tag)
                    ready.extend(graph.get_ready())
                    with job.lock:
                        progress["completed"] += 1
                        job.result_saved()
        if failed:
            with job.lock:
                progress["current"] = failed[0]
                job.changed_locked()
            raise failed[1]
        return holds

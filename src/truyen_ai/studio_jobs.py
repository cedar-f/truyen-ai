"""Background work, job progress and per-step usage for the web studio."""
from __future__ import annotations

import json
import hashlib
import threading
import time
from contextlib import contextmanager
from copy import deepcopy
from uuid import uuid4

from .agents import SKILLS, CodexTimeout, retry_timeout
from .contracts import CONTRACTS, validate
from .store import StoryError, digest, json_text, read_json, write_json
from .web_auth import USAGE_FIELDS
from .prompt_library import chapter_prompt, prompt as load_prompt
from .work_control import WorkStopped, check_cancelled


class StudioJobs:
    def __init__(self, ledger=None):
        self.lock = threading.Condition()
        self.ledger = ledger
        self.jobs = {}
        self.active = {}

    def start(self, story: str, chapter: int, kind: str, perform, *, scope="2", step="", summary=None,
              surface="", request_text="", source_revision="", chat_id="", review_revision="", image_batch="",
              image_id="", parent_job="", cluster_end=None, metadata=None) -> dict:
        key = (story, kind)
        if kind == "chat":
            key += (chapter, chat_id)
        elif kind in {"repair", "cluster", "sequence"} or (kind == "flow" and parent_job):
            key += (chapter,)
        with self.lock:
            if key in self.active:
                raise StoryError("Dự án này đang có công việc cùng loại.")
            job = StudioJob(story, chapter, kind, scope, step, self.lock, self.ledger)
            job.data.update(surface=surface, requestText=request_text, sourceRevision=source_revision, chatId=chat_id)
            if metadata:
                job.data.update(metadata)
            if parent_job:
                job.data["parentJob"] = parent_job
            if cluster_end is not None:
                job.data.update(firstChapter=chapter, lastChapter=cluster_end)
            if review_revision:
                job.data["reviewRevision"] = review_revision
            if image_batch:
                job.data["imageBatch"] = image_batch
            if image_id:
                job.data["imageId"] = image_id
            self.active[key] = job.id
            self.jobs[job.id] = job
            closed = [tag for tag, item in self.jobs.items() if item.data["ended"] is not None]
            for tag in closed[:-60]:
                del self.jobs[tag]
            self.lock.notify_all()
        threading.Thread(target=self._perform, args=(job, key, perform, summary), daemon=True).start()
        return self.get(job.id)

    def _perform(self, job, key, perform, summary) -> None:
        try:
            job.update(state="running")
            job.checkpoint()
            perform(job)
            with self.lock:
                if job.data["state"] == "running":
                    job.data["state"] = "done"
        except WorkStopped as exc:
            job.update(state=exc.state, message=str(exc))
        except (StoryError, OSError, ValueError) as exc:
            job.update(state="error", message=str(exc))
        except Exception as exc:
            job.update(state="error", message=f"Lỗi trong Studio · {type(exc).__name__} · {exc}")
        finally:
            with self.lock:
                job.data["ended"] = time.time()
                try:
                    if self.ledger and job.data["kind"] not in {"flow", "cluster"} and not job.data["stepRuns"]:
                        attempt = job._usage_attempt_locked()
                        self.ledger.finish(attempt, job.data["state"], job.data["ended"])
                    if summary:
                        write_json(summary, job.data)
                except OSError as exc:
                    job.data.update(state="error", message=f"Không lưu được trạng thái công việc · {exc}")
                finally:
                    self.active.pop(key, None)
                    job.changed_locked()

    def ensure_idle(self, story: str) -> None:
        with self.while_idle(story):
            pass

    @contextmanager
    def while_idle(self, story: str, *, all_jobs=False, include_images=False, chapter=None, allow_report=False):
        with self.lock:
            active = [self.jobs[tag].data for key, tag in self.active.items() if key[0] == story]
            busy = any(
                (all_jobs or row["kind"] in {"flow", "cluster", "bible"}) and not (
                    allow_report and row["kind"] == "sequence"
                ) and (
                    chapter is None or row["kind"] == "bible" or row["kind"] != "cluster" and row["chapter"] == chapter
                ) for row in active
            )
            if include_images:
                busy = busy or any((story, kind) in self.active for kind in ("image", "research"))
            if busy:
                raise StoryError("Chờ công việc đang chạy dừng hoặc hoàn tất để chỉnh dữ liệu.")
            yield

    def shutdown(self, timeout=45):
        with self.lock:
            for tag in self.active.values():
                self.jobs[tag].cancel.set()
            self.lock.notify_all()
            return self.lock.wait_for(lambda: not self.active, timeout=timeout)

    def forget(self, story: str, *, chapter=None, chat_id=None):
        with self.lock:
            if chat_id is not None and (story, "chat", chapter, chat_id) in self.active:
                raise StoryError("Chờ cuộc chat này trả lời xong trước khi xóa.")
            finished = [tag for tag, job in self.jobs.items() if job.data["story"] == story
                        and (chapter is None or job.data["chapter"] == chapter)
                        and (chat_id is None or job.data["kind"] == "chat" and job.data["chatId"] == chat_id)]
            for tag in finished:
                del self.jobs[tag]

    def events(self, story: str, chapter: int):
        previous = {}
        while True:
            with self.lock:
                current = {}

                def changed():
                    current.clear()
                    for job in reversed(self.jobs.values()):
                        data = job.data
                        if data["story"] == story and data["chapter"] == chapter:
                            key = (data["kind"], data["chatId"]) if data["kind"] == "chat" else data["kind"]
                            current.setdefault(key, data)
                    return any(previous.get(kind) != (data["id"], data["sequence"])
                               for kind, data in current.items())

                self.lock.wait_for(changed, timeout=12)
                updates = []
                for kind, data in current.items():
                    version = (data["id"], data["sequence"])
                    if previous.get(kind) != version:
                        previous[kind] = version
                        updates.append(deepcopy(data))
            yield updates

    def get(self, tag: str) -> dict:
        with self.lock:
            if tag not in self.jobs:
                raise StoryError("Công việc này đã hết phiên theo dõi.")
            return deepcopy(self.jobs[tag].data)

    def running(self) -> list[dict]:
        keys = ("id", "story", "chapter", "kind", "state", "step", "scope", "stepAction", "stopRequested", "imageId",
                "parentJob", "firstChapter", "lastChapter", "surface", "stepTitle",
                "phase", "message")
        with self.lock:
            rows = []
            for tag in self.active.values():
                data = self.jobs[tag].data
                if data["state"] not in {"queued", "running"}:
                    continue
                row = {key: deepcopy(data[key]) for key in keys if key in data}
                value = data.get("value")
                if isinstance(value, dict) and {"completed", "total"} <= value.keys():
                    fields = ("current", "completed", "total", "operation", "generating", "reviewing")
                    row["value"] = {key: deepcopy(value[key]) for key in fields if key in value}
                rows.append(row)
            return rows

    def recent(self, surface: str) -> dict:
        with self.lock:
            return {tag: deepcopy(job.data) for tag, job in self.jobs.items() if job.data.get("surface") == surface}

    def control(self, story: str, chapter: int, tag: str, mode: str) -> dict:
        with self.lock:
            job = self.jobs.get(tag)
            if not job or job.data["story"] != story or job.data["chapter"] != chapter:
                raise StoryError("Lượt chạy đã thay đổi. Mở lại danh sách công việc.")
            if job.data["state"] not in {"queued", "running"}:
                return deepcopy(job.data)
            if mode == "cancel":
                self._cancel_tree(job)
            elif mode == "pause" and (job.data.get("stepAction") == "write" or job.data.get("previewOnly")
                                     or job.data.get("passageOnly")):
                if not job.cancel.is_set():
                    job.update(stopRequested=mode)
            else:
                raise StoryError("Lượt này cần đang ở bước Biên kịch để dừng sau đoạn.")
            return deepcopy(job.data)

    def _cancel_tree(self, job):
        job.cancel.set()
        job.update(stopRequested="cancel")
        for child_id in self.active.values():
            child = self.jobs[child_id]
            if child.data.get("parentJob") == job.id:
                self._cancel_tree(child)

    def wait_for(self, tag, parent):
        with self.lock:
            self.lock.wait_for(lambda: self.jobs[tag].data["ended"] is not None or parent.cancel.is_set())
            parent.checkpoint()
            return deepcopy(self.jobs[tag].data)

    def active_job(self, story, kind):
        with self.lock:
            return self.active.get((story, kind), "")

    def latest(self, story: str, kind: str, chapter: int | None = None, *, chat_id=None) -> dict | None:
        with self.lock:
            for item in reversed(self.jobs.values()):
                value = item.data
                if value["story"] == story and value["kind"] == kind and (
                    chapter is None or value["chapter"] == chapter
                ) and (chat_id is None or value["chatId"] == chat_id):
                    return deepcopy(value)
        return None


class StudioJob:
    def __init__(self, story, chapter, kind, scope, step, lock, ledger=None):
        self.id = uuid4().hex[:16]
        self.lock = lock
        self.ledger = ledger
        self.usage_attempt = None
        self.step_context = threading.local()
        self.cancel = threading.Event()
        self.data = {
            "id": self.id, "story": story, "chapter": chapter, "kind": kind, "scope": scope, "rootScope": scope, "step": step,
            "state": "queued", "sequence": 0, "usage": {}, "context": None, "model": None, "message": "", "answer": "",
            "logs": [], "completed": [], "stepRuns": {}, "started": time.time(), "ended": None, "value": None,
            "resultVersion": 0, "stopRequested": "",
        }

    def changed_locked(self) -> None:
        self.data["sequence"] += 1
        self.lock.notify_all()

    def update(self, **values) -> None:
        with self.lock:
            self.data.update(values)
            self.changed_locked()

    def checkpoint(self, *, between_sections=False) -> None:
        check_cancelled(self.cancel)
        if between_sections and self.data["stopRequested"] == "pause":
            if self.data.get("previewOnly") or self.data.get("passageOnly"):
                raise WorkStopped("paused", "Đã tạm dừng Flow 3. Tiếp tục từ kết quả đã lưu.")
            raise WorkStopped("paused")

    def progress(self, kind, current, completed, total, *, saved=False) -> None:
        with self.lock:
            self.data["value"] = {"type": kind, "current": current, "completed": completed, "total": total}
            if saved:
                self.data["resultVersion"] += 1
            self.changed_locked()

    def result_saved(self) -> None:
        with self.lock:
            self.data["resultVersion"] += 1
            self.changed_locked()

    def _step_locked(self):
        key = getattr(self.step_context, "key", None) or f"{self.data['scope']}:{self.data['step']}"
        return self.data["stepRuns"].get(key)

    @contextmanager
    def at_step(self, scope, tag):
        previous = getattr(self.step_context, "key", None)
        self.step_context.key = f"{scope}:{tag}"
        try:
            yield
        finally:
            self.step_context.key = previous

    def _focus_locked(self, scope, step):
        self.data.update(step=step["id"], scope=scope, stepAction=step.get("action"), stepTitle=step.get("title"), message="", model=None,
                         answer="", value=None)

    def focus_step(self, scope, step):
        with self.lock:
            if (scope, step["id"]) != (self.data["scope"], self.data["step"]):
                self._focus_locked(scope, step)
                self.changed_locked()

    def log(self, message: str) -> None:
        with self.lock:
            message = str(message)
            self.data["logs"] = [*self.data["logs"][-39:], message]
            step = self._step_locked()
            if step and step["ended"] is None:
                step["logs"] = [*step["logs"][-39:], {"time": time.time(), "text": message}]
            self.changed_locked()

    def begin_step(self, scope, step, flow_version, *, foreground=True):
        with self.lock:
            tag = step["id"]
            if foreground:
                self._focus_locked(scope, step)
            started = time.time()
            report = {
                "job": self.id, "mark": step["mark"], "flowVersion": flow_version,
                "state": "running", "started": started, "ended": None,
                "models": [], "usage": {}, "logs": [], "message": "",
            }
            if self.ledger:
                report["usageAttempt"] = self.ledger.start(self.data, scope, tag, step.get("title", tag), started)
            self.data["stepRuns"][f"{scope}:{tag}"] = report
            self.changed_locked()

    def finish_step(self, scope, tag, state, message="") -> dict:
        with self.lock:
            key = f"{scope}:{tag}"
            step = self.data["stepRuns"][key]
            step.update(state=state, ended=time.time(), message=message)
            if attempt := step.get("usageAttempt"):
                self.ledger.finish(attempt, state, step["ended"])
            if state == "done":
                self.data["completed"].append(key)
            self.changed_locked()
            return deepcopy(step)

    def configure_model(self, options) -> None:
        with self.lock:
            self.data["model"] = options.get("model")
            step = self._step_locked()
            if step and step["ended"] is None:
                step.update(modelConfigured=options.get("model"), effort=options.get("effort"))
            self.changed_locked()

    def set_model(self, model) -> None:
        if model:
            with self.lock:
                self._model_locked(model)
                self.changed_locked()

    def _model_locked(self, model):
        step = self._step_locked()
        if step is self.data["stepRuns"].get(f"{self.data['scope']}:{self.data['step']}"):
            self.data["model"] = model
        if step and step["ended"] is None and model not in step["models"]:
            step["models"].append(model)

    def _usage_attempt_locked(self):
        if step := self._step_locked():
            return step.get("usageAttempt")
        kind = self.data["kind"]
        if self.ledger and not self.usage_attempt and kind != "flow":
            title = {"sequence": "Góp ý liên kết toàn chương", "chat": "Chat AI", "repair": "Sửa kịch bản", "image": "Xử lý ảnh", "audition": "Nghe thử giọng",
                     "research": "Nghiên cứu tạo hình"}
            self.usage_attempt = self.ledger.start(self.data, self.data["scope"], kind,
                                                   title.get(kind, kind), self.data["started"])
        return self.usage_attempt

    def cache_hit(self):
        with self.lock:
            if attempt := self._usage_attempt_locked():
                self.ledger.saved(attempt)

    def stream(self, initial_totals=None, observe=None):
        previous_totals = initial_totals or {}
        consumed = {}

        def emit(*, delta="", usage=None, model=None):
            nonlocal previous_totals
            with self.lock:
                if delta:
                    self.data["answer"] += delta
                if model:
                    self._model_locked(model)
                if usage is not None:
                    total = usage.get("total", {})
                    aggregate = self.data["usage"]
                    step = self._step_locked()
                    for key in USAGE_FIELDS:
                        increment = max(0, total.get(key, 0) - previous_totals.get(key, 0))
                        aggregate[key] = aggregate.get(key, 0) + increment
                        consumed[key] = consumed.get(key, 0) + increment
                        if step and step["ended"] is None:
                            step["usage"][key] = step["usage"].get(key, 0) + increment
                    previous_totals = {key: max(total.get(key, 0), previous_totals.get(key, 0)) for key in USAGE_FIELDS}
                    self.data["context"] = {
                        "used": (usage.get("last") or {}).get("totalTokens"), "size": usage.get("modelContextWindow"),
                    }
                if observe and (usage is not None or model):
                    observe(consumed, model, previous_totals)
                if delta or model or usage is not None:
                    self.changed_locked()
        return emit

    def model_call(self, provider, options, operation, invoke, *, totals=None, on_totals=None):
        with self.lock:
            attempt = self._usage_attempt_locked()
        identity = getattr(provider, "usage_account", None)
        key = self.ledger.start_call(attempt, identity() if identity else {}, options, operation) if attempt else None

        def observe(usage, model, last_totals):
            if on_totals:
                on_totals(last_totals)
            if key:
                self.ledger.observe(key, usage, model)

        state = "error"
        try:
            result = invoke(self.stream(totals, observe))
            if key and result.get("model"):
                # The streaming response already recorded usage. This also handles a final reroute with no delta.
                self.ledger.set_call_model(key, result["model"])
            state = "done"
            return result
        except WorkStopped as exc:
            state = exc.state
            raise
        except CodexTimeout:
            state = "timeout"
            raise
        finally:
            if key:
                self.ledger.finish_call(key, state)

    def codex_turn(self, provider, prompt, options, *, label="Codex", totals=None, **params):
        continuing = bool(params.get("thread_id"))
        previous = totals if continuing else None

        def save_totals(value):
            nonlocal previous
            previous = value

        def execute():
            self.checkpoint()
            self.set_model(options.get("model"))
            turn = self.model_call(
                provider, options, label, lambda emit: provider.turn(prompt, options, emit=emit, cancel=self.cancel, **params),
                totals=previous, on_totals=save_totals if continuing else None,
            )
            self.checkpoint()
            self.set_model(turn.get("model"))
            return turn

        return retry_timeout(execute, self.log, label, on_retry=lambda: self.update(answer=""))

    def snapshot_usage(self) -> dict:
        with self.lock:
            return dict(self.data["usage"])


class StudioAgent:
    def __init__(self, project, cache, provider, options, instructions, job, timeout, *, series=None, layout_cache_options=()):
        self.project = project
        self.cache = cache
        self.provider = provider
        self.options = options
        self.instructions = instructions
        self.job = job
        self.timeout = timeout
        self.series = series
        self.layout_cache_options = layout_cache_options

    def run(self, role, unit, payload, check=None) -> dict:
        self.job.checkpoint()
        schema = CONTRACTS.get(role + "-dual", CONTRACTS[role]) if self.series is not None else CONTRACTS[role]
        skill = SKILLS[role]
        override = chapter_prompt(self.cache.parent.parent, "read" if role == "read-batch" else role)
        instructions = "\n".join(filter(None, (self.instructions, override)))
        sentinel = ""
        if self.series is not None:
            if role == "read-batch":
                sentinel = "<<<EOF_CANARY:" + digest(json_text(payload))[:16] + ">>>"
            rules = {"read": "read", "read-batch": "read", "write": "script", "review": "script-review",
                     "art": "storyboard", "scene-art": "storyboard"}
            policy = load_prompt("dual-" + rules[role]) if role in rules else ""
            if role == "art":
                policy += "\n\n" + load_prompt("visual-execution-language")
            scoped = dict(payload)
            if role in {"write", "review"}:
                source = json_text({key: payload[key] for key in ("source", "facts", "scenes") if key in payload}).casefold()
                scoped["address_matrix_vi"] = {pair: value for pair, value in self.series.get("address_matrix_vi", {}).items()
                                               if all(name.strip().casefold() in source
                                                      for name in pair.replace("->", "→").split("→"))}
            prompt = load_prompt("agent-turn-dual", policy=policy,
                                 series=json_text({key: self.series.get(key) for key in
                                                   ("glossary_vi_en", "canonical_style_en")}),
                                 instructions=instructions, payload=json_text(scoped))
            if sentinel:
                prompt += "\n" + sentinel
        else:
            guide = (self.project / ".agents" / "skills" / skill / "SKILL.md").read_text(encoding="utf-8-sig")
            if role == "read-batch":
                guide += "\n\n" + load_prompt("reading-batch")
            prompt = load_prompt("agent-turn", guide=guide, instructions=instructions, payload=json_text(payload))
        def validate_turn(result):
            if sentinel and result["eof_canary"] != sentinel:
                raise StoryError(f"Lượt đọc {unit} trả sai dấu kiểm cuối dữ liệu. Chạy lại kiểm tra.")
            if sentinel:
                source = {row["segment_id"]: row["source"] for row in payload["segments"]}
                for row in result["sections"]:
                    original = source.get(row["segment_id"], "")
                    if any(not quote.strip() or quote not in original for quote in row["facts"]["evidence_quotes"]):
                        raise StoryError(f"Trích đoạn ở {row['segment_id']} chưa khớp văn bản nguồn.")
            if check:
                check(result)

        label = {"scene-art": "Bố cục và bối cảnh", "art": "Viết prompt khung tranh"}.get(role, skill)
        return self.request(role, unit, schema, prompt, label, check=validate_turn)

    def request(self, role, unit, schema, prompt, label, *, check=None, images=()):
        self.job.checkpoint()
        if self.job.data.get("previewOnly") or self.job.data.get("passageOnly"):
            self.job.checkpoint(between_sections=True)
        content = [getattr(self.provider, "name", "codex"), schema, prompt]
        if images:
            content.append([hashlib.sha256(path.read_bytes()).hexdigest() for path in images])

        def cache_path(model_options):
            key = digest(json_text([*content, model_options]))[:20]
            return self.cache / f"{role}-{unit}-{key}.json"

        path = cache_path(self.options)
        candidates = (path,)
        if role == "scene-art":
            # A checked layout remains usable when only the selected model changes.
            path = cache_path("scene-layout-v1")
            candidates = (path, *candidates, *(cache_path(options) for options in self.layout_cache_options))
        existing = next((candidate for candidate in candidates if candidate.is_file()), None)
        if existing:
            result = read_json(existing)
            self.job.log(f"Dùng kết quả đã lưu · {label} · {unit}")
        else:
            provider_label = getattr(self.provider, "label", "Codex")
            self.job.log(f"{provider_label} · {label} · {unit}")
            usage_label = provider_label if role in SKILLS else f"{label} · {unit}"
            turn = self.job.codex_turn(self.provider, prompt, self.options, label=usage_label,
                                       schema=schema, timeout=self.timeout, **({"images": images} if images else {}))
            try:
                result = json.loads(turn["text"])
            except json.JSONDecodeError as exc:
                raise StoryError(f"Codex trả JSON chưa hợp lệ tại {unit}.") from exc
        validate(result, schema, role)
        if check:
            check(result)
        if existing:
            self.job.cache_hit()
        if existing != path:
            write_json(path, result)
        return result

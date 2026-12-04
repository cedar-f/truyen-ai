"""Execute the split Vast image branch with one live lease and a local review queue."""
from concurrent.futures import ThreadPoolExecutor
from time import monotonic, sleep

from . import image_review, visual_prompts
from .contracts import SCRIPT_IMPACT_LIMIT
from .lora_automation import AutoLoraRun, supported as supports_auto_lora
from .providers.gpu_profiles import QWEN_2512, QWEN_DUAL, QWEN_EN_PROFILES, QWEN_FP8
from .providers.vast import VastDeadline, VastUnavailable, utc_now
from .store import StoryError
from .studio_flow import IMAGE_CREATES, IMAGE_GATES
from .studio_state import ChapterState
from .work_control import WorkStopped
from .workflow import IMAGE_WAIT_STATES

MISSING = {"Chờ ảnh", "Cần tạo lại"}
QA_CALL_SECONDS = 90
CHARACTER_QA_CALL_SECONDS = 60 * 60


class VastImageRun:
    def __init__(self, studio, run, job, gpu, flow, rows, defaults, *, target="", automatic=False):
        self.studio, self.run, self.job, self.gpu = studio, run, job, gpu
        self.flow, self.defaults = flow, defaults
        self.target, self.automatic = target, automatic
        self.video_size = studio._video_size(flow)
        self.impact_limit = job.data.get("automation", {}).get("impactLimit", SCRIPT_IMPACT_LIMIT)
        self.open_steps = {}
        self.audits = {}
        self.failed = {}
        self.options = {}
        self.idle_since = None
        self.generated = 0
        self.compiled = False
        self.lora = None
        completed = {node["id"] for node in rows if node["status"] == "done"}
        by_id = {node["id"]: node["action"] for node in rows}
        per_item_deps = {gate: {IMAGE_CREATES[kind]} for kind, gate in IMAGE_GATES.items()}
        per_item_deps[IMAGE_CREATES["shot"]] = {IMAGE_GATES["reference"], IMAGE_GATES["background"]}
        self.stages = {
            node["action"]: node for node in rows
            if node["settings"].get("imageProvider") == "vast"
            and (not target or target == node["id"])
            and all(dep in completed or by_id[dep] in per_item_deps.get(node["action"], ())
                    for dep in node["after"])
        }
        automation = job.data.get("automation", {})
        if (automatic and not target and automation.get("autoLora") and supports_auto_lora(gpu.config)
                and IMAGE_CREATES["shot"] in self.stages):
            self.lora = AutoLoraRun(run, job, studio.gpu_worker, studio.provider)

    def begin(self, action, *, foreground=True):
        node = self.stages[action]
        if action not in self.open_steps:
            self.job.begin_step("2", node, self.flow["version"], foreground=foreground)
            self.open_steps[action] = node
            with self.job.at_step("2", node["id"]):
                self.job.log(node["title"])
        elif foreground:
            self.job.focus_step("2", node)
        return node

    def candidates(self, plan):
        missing = set(self.run.missing_references(plan))
        kinds = [kind for kind, action in IMAGE_CREATES.items()
                 if action in self.stages or IMAGE_GATES[kind] in self.stages]
        jobs = [item for item in self.run.image_jobs(plan) if item["kind"] in kinds
                and (item["kind"] != "reference" or item["id"] in missing)]
        jobs.sort(key=lambda item: kinds.index(item["kind"]))
        return [(item, self.run.job_status(plan, item)) for item in jobs]

    def audit_options(self, kind):
        if kind not in self.options:
            node = self.review_nodes.get(kind)
            if node is None:
                raise StoryError("Cấu hình Vast.ai cần bước kiểm định cho nhóm ảnh này.")
            _, self.options[kind] = self.studio._image_options(self.job, node, {})
        return self.options[kind]

    def inspect(self, item, node):
        with self.job.at_step("2", node["id"]):
            plan = self.run.plan()
            current = self.run.job(plan, item["id"])
            options = self.audit_options(item["kind"])
            timeout = (CHARACTER_QA_CALL_SECONDS if item["kind"] == "reference"
                       else min(QA_CALL_SECONDS, self.studio._ai_timeout(self.run, self.job)))
            report = image_review.inspect(
                self.run, plan, current, self.studio.provider, self.job, options, timeout, self.video_size,
                scored=True, guidance="\n".join(filter(None, (node["description"], node["prompt"]))),
            )
            self.job.result_saved()
            return report

    def finish_ready_steps(self, candidates):
        for action, node in list(self.open_steps.items()):
            create = action in IMAGE_CREATES.values()
            kind = next(kind for kind, key in (IMAGE_CREATES if create else IMAGE_GATES).items() if key == action)
            allowed = {"Đã duyệt", "Chờ duyệt"} if create else {"Đã duyệt"}
            if all(status in allowed for item, status in candidates if item["kind"] == kind):
                self.studio._finish_step(self.run, self.job, "2", node["id"], "done")
                del self.open_steps[action]

    def collect_audits(self):
        for tag, future in list(self.audits.items()):
            if not future.done():
                continue
            del self.audits[tag]
            try:
                result = future.result()
                if message := result.get("error"):
                    self.failed[tag] = f"Chưa kiểm định được {tag}. {message}"
            except image_review.ImageReviewChanged as exc:
                self.failed[tag] = str(exc)

    def review(self, plan, item, pool):
        tag, kind = item["id"], item["kind"]
        action = IMAGE_GATES[kind]
        if action not in self.stages or tag in self.audits or tag in self.failed:
            return None
        quality = image_review.summary(self.run, plan, item, self.video_size, impact_limit=self.impact_limit) or {}
        if self.automatic:
            changed, message = image_review.finish_repair(self.run, item, quality, self.job)
            if message:
                self.failed[tag] = message
            if changed or message:
                return changed or None
        if not self.automatic and quality.get("scored") and quality.get("checked"):
            return None
        if self.automatic and quality.get("canUpscale"):
            node = self.begin(action, foreground=not self.gpu.session)
            with self.job.at_step("2", node["id"]):
                revision = self.run.image_request(plan, item)["revision"]
                self.studio._resize_image(self.run, self.job, item, revision, self.video_size)
            return True
        if not quality.get("checked") or not quality.get("scored"):
            if not self.audits:
                node = self.begin(action, foreground=not self.gpu.session)
                if self.gpu.session:
                    rental = self.gpu.session.rental
                    if not rental.row.get("reviewStartedAt"):
                        rental.save(reviewStartedAt=utc_now())
                self.audits[tag] = pool.submit(self.inspect, item, node)
            return None
        if not self.automatic:
            return None
        if not quality["issues"]:
            node = self.begin(action, foreground=not self.gpu.session)
            with self.job.at_step("2", node["id"]):
                revision = self.run.image_request(plan, item)["revision"]
                self.run.approve_image(tag, expected_revision=revision)
                self.job.log(f"Đã duyệt ảnh {tag}.")
                self.job.result_saved()
            return True
        if quality["repairScope"] == "FIX_BASE_ASSET":
            self.failed[tag] = f"{tag} cần kiểm tra lại tài sản đã duyệt · {quality['suspectAsset']}."
            return None
        if self.gpu.config["settings"].get("vastModel") in QWEN_EN_PROFILES and not quality["editInstructionEn"]:
            self.failed[tag] = f"{tag} cần chỉ dẫn sửa ảnh tiếng Anh trước khi chạy tiếp."
            return None
        deferred = item.get("render_route", {}).get("deferredCharacter")
        if deferred and any(issue["code"] == "identity" for issue in quality["issues"]):
            if quality["suspectAsset"] != deferred or not image_review.repair_region(quality):
                self.failed[tag] = f"{tag} cần xác nhận đúng nhân vật và vùng mặt trước khi sửa tiếp."
                return None
        if item.get("image_repair", {}).get("auto_attempts", 0) < image_review.MAX_REPAIRS and IMAGE_CREATES[kind] in self.stages:
            return quality
        self.failed[tag] = f"{tag} cần duyệt thủ công sau kiểm định ảnh."
        return None

    def render(self, plan, item, quality):
        tag, kind = item["id"], item["kind"]
        node = self.begin(IMAGE_GATES[kind] if quality else IMAGE_CREATES[kind])
        revision = self.run.image_request(plan, item)["revision"]
        request, refs = self.studio._image_inputs(self.run, plan, item, revision, approved_previous=True)
        if not quality and kind == "shot" and self.run.reuse_recall(tag):
            self.job.cache_hit()
            self.job.log(f"Dùng lại khung hồi tưởng đã duyệt · {tag}")
            self.job.result_saved()
            return
        self.audit_options(kind)
        if not self.compiled and self.gpu.config["settings"].get("vastModel") in QWEN_EN_PROFILES:
            guidance = {image_kind: self.stages[action]["prompt"] for image_kind, action in IMAGE_CREATES.items()
                        if action in self.stages}
            pending = [current for current, status in self.candidates(plan) if status in MISSING | IMAGE_WAIT_STATES
                       and current["kind"] in guidance]
            visual_prompts.compile_pending(self.run, self.studio.provider, self.job, self.audit_options(kind), pending,
                                           guidance, self.studio._ai_timeout(self.run, self.job))
            self.compiled = True
            plan = self.run.plan()
            item = self.run.job(plan, tag)
            revision = self.run.image_request(plan, item)["revision"]
            request, refs = self.studio._image_inputs(self.run, plan, item, revision, approved_previous=True)
        self.finish_idle()
        if not self.gpu.requested:
            candidates = self.candidates(plan)
            pending_ids = (candidate["id"] for candidate, status in candidates
                           if status != "Đã duyệt" and IMAGE_CREATES[candidate["kind"]] in self.stages)
            self.studio.check_lora_sources(self.run, self.gpu.config["settings"], pending_ids,
                                          allow_missing_character=bool(self.lora))
            if self.lora and self.lora.needs_training_worker(plan, candidates):
                self.gpu.training_minutes = self.job.data["automation"]["loraMinutes"]
        selected = self.gpu.config["settings"].get("vastModel")
        repair = ""
        if quality:
            refs.insert(0, self.run.store.asset(item["file"]))
            english = selected in QWEN_EN_PROFILES
            region = image_review.repair_region(quality) if english else None
            request["imageRepair"] = image_review.guarded_repair(self.run, item, quality, box=region)
            repair = quality["editInstructionEn"] if english else quality["prompt"]
            if region and (deferred := item.get("render_route", {}).get("deferredCharacter")) == quality["suspectAsset"]:
                request["repairCharacter"] = deferred
            self.job.log(f"{'Sửa vùng' if region else 'Sửa cả ảnh'} · {tag}")
        tasks = [(tag, request, refs, repair)]
        frames = (self.studio._vast_frames(self.run, tasks, self.video_size, QWEN_DUAL, node["prompt"],
                                           allow_missing_character=bool(self.lora)) if selected == QWEN_DUAL.id else None)
        session = self.gpu.acquire()
        rental, draw = session.rental, session.draw
        self.job.configure_model({"model": rental.profile.label})
        self.job.set_model(rental.profile.label)
        if self.lora and kind == "shot":
            self.lora.prepare_for_shot(plan, item, session, self.audit_options(kind))
            frames = None
        if frames is None:
            frames = self.studio._vast_frames(self.run, tasks, self.video_size, rental.profile, node["prompt"],
                                              allow_missing_character=bool(self.lora))
        if rental.profile == QWEN_DUAL:
            route = request["renderRoute"]
            model = QWEN_2512 if route["model"] == QWEN_2512.id else QWEN_FP8
            self.job.set_model(model.label)
            self.job.log(f"{tag} · {route['mode']} · {model.label}")
            if not quality and route.get("deferredCharacter"):
                self.job.log(f"{tag} · Kiểm tra riêng nhận diện {route['deferredCharacter']} sau lượt bố cục.")

        def saved(tag, data):
            self.studio._save_generated(self.run, self.job, tag, request, data, "vast-comfy")
            self.generated += 1
            self.job.progress("image", tag, self.generated, max(self.generated, len(self.candidates(self.run.plan()))),
                              saved=True)

        draw(frames, saved)

    def finish_idle(self):
        if self.idle_since is not None and self.gpu.session:
            rental = self.gpu.session.rental
            duration = rental.row.get("reviewIdleSeconds", 0) + monotonic() - self.idle_since
            rental.save(reviewIdleSeconds=round(duration, 2))
        self.idle_since = None

    def idle(self):
        if self.gpu.session and self.idle_since is None:
            self.idle_since = monotonic()
        sleep(0.1)

    def _run(self, pool):
        while True:
            self.job.checkpoint()
            self.collect_audits()
            plan = self.run.plan()
            candidates = self.candidates(plan)
            self.finish_ready_steps(candidates)
            render = []
            updated = False
            for item, status in candidates:
                if status in MISSING and IMAGE_CREATES[item["kind"]] in self.stages:
                    render.append((item, None))
                elif status == "Chờ duyệt":
                    review = self.review(plan, item, pool)
                    if review is True:
                        updated = True
                        break
                    if review:
                        render.append((item, review))
            if updated:
                continue
            if render:
                self.render(plan, *render[0])
                continue
            if not self.audits:
                return
            self.idle()

    def execute(self, rows):
        self.review_nodes = {kind: node for kind, action in IMAGE_GATES.items()
                             for node in rows if node["action"] == action}
        state, message = "waiting", ""
        pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="studio-image-qa")
        try:
            try:
                self._run(pool)
            except (VastUnavailable, VastDeadline) as exc:
                message = str(exc)
                if self.gpu.session:
                    self.gpu.session.rental.save(error=message)
            except (StoryError, OSError) as exc:
                if self.gpu.session:
                    self.gpu.session.rental.save(error=str(exc)[:600])
                raise
            finally:
                try:
                    self.finish_idle()
                    if self.gpu.session and not self.audits and self.gpu.session.rental.row.get("reviewStartedAt"):
                        self.gpu.session.rental.save(reviewFinishedAt=utc_now())
                finally:
                    pool.shutdown(wait=True, cancel_futures=True)
        except WorkStopped as exc:
            state, message = exc.state, str(exc)
            raise
        except Exception as exc:
            state, message = "error", str(exc)
            raise
        finally:
            now = ChapterState(self.run).nodes("2", self.flow, self.defaults)
            by_action = {node["action"]: node for node in now}
            for action, node in self.open_steps.items():
                complete = by_action[action]["status"] == "done"
                step_message = "" if complete else message or by_action[action]["message"]
                result = "done" if complete else state
                self.studio._finish_step(self.run, self.job, "2", node["id"], result, step_message)
            pending = [node for node in now if node["action"] in self.stages and node["status"] != "done"]
        first = pending[0] if pending else None
        if first:
            message = message or next(iter(self.failed.values()), "") or first["message"] or "Còn ảnh cần chuẩn bị hoặc duyệt."
        return first, message

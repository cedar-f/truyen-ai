"""Controls for the Studio-owned Vast.ai worker, independent of workflow jobs."""
from __future__ import annotations

import threading
import time

from ..store import StoryError, read_json, write_json
from .vast import VastError, VastUnavailable, release

TERMINAL = {"destroyed", "not-created", "cleanup-pending"}


class VastControl:
    def __init__(self, journal):
        self.journal = journal
        self.path = journal.folder.parent / "vast-idle.json"
        self.settings = read_json(self.path) if self.path.is_file() else {"enabled": False, "minutes": 10}
        self.saved_at = time.monotonic()
        self.lock = threading.RLock()
        self.active = None
        self.api = None
        self.parked = None
        self.recovering = False
        self.notice = ""
        self.destroy_sequence = 0

    def configure(self, enabled, minutes):
        if type(enabled) is not bool or type(minutes) is not int or not 1 <= minutes <= 180:
            raise StoryError("Nhập thời gian nhàn rỗi từ 1 đến 180 phút.")
        with self.lock:
            self.settings = {"enabled": enabled, "minutes": minutes}
            write_json(self.path, self.settings)
            self.saved_at = time.monotonic()
        return self.view()

    def register(self, rental, api, sequence):
        with self.lock:
            self.active = rental
            self.api = api
            self.notice = ""
            if sequence != self.destroy_sequence:
                self.stop(rental, api, "Đã yêu cầu thu hồi Vast.ai khẩn cấp.")
        threading.Thread(target=self.watch, args=(rental, api), daemon=True, name="studio-vast-control").start()

    def forget(self, rental):
        with self.lock:
            if self.active is rental:
                self.active = None
                self.api = None

    def borrow(self, job, config, training_minutes):
        with self.lock:
            if self.parked:
                signature, session, stack = self.parked
                if (signature != self.signature(job, config)
                        or training_minutes is not None and not session.train
                        or session.rental.stop_reason):
                    raise VastUnavailable("Máy Vast.ai đang giữ cho chương hoặc cấu hình khác. Thu hồi máy trước khi đổi.")
                self.parked = None
                session.rental.bind(job)
                job.log("Dùng lại máy Vast.ai đang giữ cho chương.")
                return session, stack
        return None

    @staticmethod
    def signature(job, config):
        return job.data["story"], job.data["chapter"], config["settings"]

    def park(self, job, config, session, stack):
        with self.lock:
            if self.active is session.rental and not session.rental.stop_reason:
                self.parked = self.signature(job, config), session, stack
                return True
        return False

    def idle_at(self, rental):
        if self.settings["enabled"] and not rental.busy and not rental.stop_reason:
            return max(self.saved_at, rental.last_work) + self.settings["minutes"] * 60
        return None

    def view(self):
        with self.lock:
            rental = self.active
            state = {**self.settings, "instance": None, "busy": False, "idleSecondsLeft": None,
                     "recovering": self.recovering, "notice": self.notice}
            if rental:
                with rental.lock:
                    state["instance"] = {key: rental.row.get(key) for key in
                                         ("label", "instanceId", "state", "gpu", "story", "chapter", "step", "destroyReason")}
                    state["busy"] = bool(rental.busy)
                    if at := self.idle_at(rental):
                        state["idleSecondsLeft"] = max(0, int(at - time.monotonic()))
                return state
        row = next((row for row in self.journal.history() if row["state"] not in {"destroyed", "not-created"}), None)
        if row:
            state["instance"] = {**row, "state": "cleanup-pending"}
            state["instance"] = {key: state["instance"].get(key) for key in
                                 ("label", "instanceId", "state", "gpu", "story", "chapter", "step", "destroyReason")}
        return state

    def watch(self, rental, api):
        while True:
            with self.lock, rental.lock:
                if self.active is not rental or rental.row["state"] in TERMINAL:
                    return
                now = time.monotonic()
                idle_at = self.idle_at(rental)
                expired = now >= rental.deadline
                if not rental.stop_reason and (expired or idle_at is not None and now >= idle_at):
                    reason = ("Đã đến giới hạn thuê Vast.ai." if expired
                              else "Đã đủ thời gian Vast.ai nhàn rỗi.")
                    self.stop(rental, api, reason)
                    return
            time.sleep(1)

    def stop(self, rental, api, reason):
        # Called under the control lock. API cleanup runs outside workflow locks.
        with rental.lock:
            state = rental.row["state"]
            if state in {"destroying", "destroyed", "not-created"} or rental.stop_reason and state != "cleanup-pending":
                return
            rental.stop_reason = reason
            rental.save(destroyReason=reason, state="destroying")
        rental.job.log(reason)
        parked = self.parked
        self.parked = None

        def cleanup():
            try:
                if rental.row.get("instanceId"):
                    self.release_rental(rental, api, emergency=True)
                    if rental.row["state"] == "destroyed":
                        rental.job.log(f"Đã xác nhận thu hồi máy · {rental.row['instanceId']}")
            except VastError as exc:
                rental.job.log(str(exc))
            finally:
                if parked:
                    try:
                        parked[2].close()
                    except VastError as exc:
                        rental.job.log(str(exc))

        threading.Thread(target=cleanup, daemon=True, name="studio-vast-destroy").start()

    def force(self):
        with self.lock:
            self.destroy_sequence += 1
            if self.active:
                self.stop(self.active, self.api, "Đã yêu cầu thu hồi Vast.ai khẩn cấp.")
            elif not self.recovering:
                self.recovering = True
                self.notice = ""

                def recover():
                    try:
                        self.journal.recover()
                    except StoryError as exc:
                        with self.lock:
                            self.notice = str(exc)
                    finally:
                        with self.lock:
                            self.recovering = False

                threading.Thread(target=recover, daemon=True, name="studio-vast-recover").start()

    def close_parked(self, story=None, chapter=None):
        with self.lock:
            parked = self.parked
            if not parked or story is not None and parked[0][:2] != (story, chapter):
                return
            self.parked = None
        parked[2].close()

    @staticmethod
    def release_rental(rental, api, *, emergency=False):
        with rental.release_lock:
            with rental.lock:
                if rental.row["state"] in {"destroyed", "not-created"}:
                    return
                rental.save(state="destroying")
                row = dict(rental.row)
            try:
                release(api, row, emergency=emergency)
            finally:
                with rental.lock:
                    if "cleanupError" not in row:
                        rental.row.pop("cleanupError", None)
                    rental.save(**{key: row[key] for key in (
                        "state", "instanceId", "destroyStartedAt", "destroyConfirmedAt", "destroySeconds",
                        "cleanupError", "rentalSeconds", "estimatedRentalUsd",
                    ) if key in row})

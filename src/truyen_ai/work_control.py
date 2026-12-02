"""Cooperative stop signals shared by Studio jobs and their backends."""


class WorkStopped(Exception):
    def __init__(self, state="cancelled", message=""):
        self.state = state
        super().__init__(message or (
            "Đã dừng sau đoạn đang chạy. Bạn có thể sửa các đoạn đã lưu."
            if state == "paused" else "Đã hủy lượt chạy. Các kết quả đã lưu vẫn có thể dùng."
        ))


def check_cancelled(cancel) -> None:
    if cancel is not None and cancel.is_set():
        raise WorkStopped()

"""Load the approved chapter-one storyboard and model sheet through the image jobs."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from truyen_ai.media import ffmpeg
from truyen_ai.store import Store, StoryError
from truyen_ai.workflow import ChapterRun


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    here = Path(__file__).resolve().parent
    store = Store(here.parents[1])
    run = ChapterRun(store, "hac-am-tay-du", 1)
    plan = run.plan()
    shots = [item for item in plan["jobs"] if item["kind"] == "shot"]
    references = [item for item in plan["jobs"] if item["kind"] == "reference"]
    if len(shots) != 6 or any(item["title"] != "Tôn Ngộ Không" for item in references):
        raise StoryError("Tờ storyboard này khớp bản thử sáu cảnh dùng mẫu Tôn Ngộ Không.")
    sheet = here / "art" / "ngo-khong-model-sheet.png"
    board = here / "art" / "chuong-01-storyboard.png"
    for item in references:
        run.import_image(item["id"], sheet, "imagegen-pilot")
        run.approve_image(item["id"])
    with Image.open(board) as original:
        width, height = original.size
    with TemporaryDirectory(dir=run.path, prefix="panels-") as temporary:
        for index, item in enumerate(shots):
            row, column = divmod(index, 2)
            left, right = width * column // 2 + 2, width * (column + 1) // 2 - 2
            top, bottom = height * row // 3 + 2, height * (row + 1) // 3 - 2
            panel = Path(temporary) / (item["id"] + ".png")
            ffmpeg("-i", board, "-vf", f"crop={right-left}:{bottom-top}:{left}:{top}:exact=1",
                   "-frames:v", "1", panel)
            run.import_image(item["id"], panel, "imagegen-pilot")
            run.approve_image(item["id"])
            print("Đã duyệt ảnh", item["id"], item["title"])


if __name__ == "__main__":
    main()

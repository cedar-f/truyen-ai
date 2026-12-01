"""Replay the two contact sheets through the 12 image jobs of the expanded example."""
import argparse
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from truyen_ai.media import ffmpeg
from truyen_ai.store import Store, StoryError
from truyen_ai.workflow import ChapterRun

# Each item is (sheet, panel). Panels use reading order within a 2 × 3 sheet.
PANELS = [(0, 0), (1, 0), (0, 1), (1, 1), (0, 2), (1, 2),
          (0, 3), (1, 3), (0, 4), (1, 4), (1, 5), (0, 5)]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("--gemini-s004", type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    run = ChapterRun(Store(here.parents[1]), "hac-am-tay-du", 1)
    plan = run.plan()
    shots = [job for job in plan["jobs"] if job["kind"] == "shot"]
    if len(shots) != len(PANELS):
        raise StoryError("Kịch bản mở rộng cần 12 khung để ghép với tờ storyboard.")
    for job in plan["jobs"]:
        if job["kind"] == "reference" and run.job_status(plan, job) != "Đã duyệt":
            if job["title"] != "Tôn Ngộ Không":
                raise StoryError("Cần nhập ảnh mẫu cho " + job["title"])
            run.import_image(job["id"], here / "art" / "ngo-khong-model-sheet.png", "imagegen-pilot")
            run.approve_image(job["id"])
    sheets = [here / "art" / filename for filename in ("chuong-01-storyboard.png", "chuong-01-them-khung.png")]
    sizes = []
    for sheet in sheets:
        with Image.open(sheet) as original:
            sizes.append(original.size)
    with TemporaryDirectory(dir=run.path, prefix="panels-expanded-") as temporary:
        for job, (sheet, index) in zip(shots, PANELS):
            if job["id"] == "s004" and args.gemini_s004:
                run.import_image(job["id"], args.gemini_s004, "gemini-apps")
            elif job["origin"] == "gemini-apps" and job["file"]:
                # The repeatable sample import retains a chosen Gemini result.
                pass
            else:
                row, column = divmod(index, 2)
                width, height = sizes[sheet]
                left, right = width * column // 2 + 2, width * (column + 1) // 2 - 2
                top, bottom = height * row // 3 + 2, height * (row + 1) // 3 - 2
                panel = Path(temporary) / (job["id"] + ".png")
                ffmpeg("-i", sheets[sheet], "-vf", f"crop={right-left}:{bottom-top}:{left}:{top}:exact=1",
                       "-frames:v", "1", panel)
                run.import_image(job["id"], panel, "imagegen-expanded")
            run.approve_image(job["id"])
            print("Đã duyệt", job["id"], job["title"])


if __name__ == "__main__":
    main()

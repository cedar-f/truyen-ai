"""Import the reference sheets and shots for the revised Chapter 1 example."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from truyen_ai.media import ffmpeg
from truyen_ai.store import Store, StoryError, digest, json_text, read_json
from truyen_ai.workflow import ChapterRun

DIRECT_REFERENCES = {
    "Tôn Ngộ Không": "ngo-khong-model-sheet",
    "Như Lai": "nhu-lai-model-sheet",
    "Đường Tăng": "duong-tang-model-sheet",
}
SUPPORTING_REFERENCES = {"Quan Thế Âm": 0, "Trư Bát Giới": 1, "Sa Tăng": 2}
SHEETS = ("hoi-uc-dien-da", "linh-son-ngu-hanh-son", "tay-hanh-va-cuoc-cuoc", "dong-doi-va-kim-co")
# Each pair is a sheet index and its quadrant in reading order.
# None uses the standalone Hoa Quả Sơn painting.
PANELS = [
    (0, 0), (0, 1), (0, 2), None, (0, 3),
    (1, 1), (1, 2), (1, 3), (2, 0), (2, 1),
    (2, 2), (2, 3), (0, 0), (3, 0), (3, 1), (3, 2), (3, 3), (1, 1),
]


def extract_panel(source: Path, target: Path, columns: int, rows: int, index: int) -> Path:
    with Image.open(source) as image:
        width, height = image.size
    row, column = divmod(index, columns)
    left, right = width * column // columns + 2, width * (column + 1) // columns - 2
    top, bottom = height * row // rows + 2, height * (row + 1) // rows - 2
    ffmpeg("-i", source, "-vf", f"crop={right-left}:{bottom-top}:{left}:{top}:exact=1",
           "-frames:v", "1", target)
    return target


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    example = Path(__file__).resolve().parent
    run = ChapterRun(Store(example.parents[1]), "hac-am-tay-du", 1)
    plan = run.plan()
    script = read_json(example / "kich-ban-co-loi-binh.json")
    if plan["script_hash"] != digest(json_text(script)):
        raise StoryError("Duyệt và chuẩn bị ảnh cho kịch bản 18 cảnh của ví dụ trước.")
    shots = [job for job in plan["jobs"] if job["kind"] == "shot"]
    if len(shots) != len(PANELS):
        raise StoryError("Số công việc trong kịch bản không khớp storyboard 18 cảnh.")
    art = example / "art"

    with TemporaryDirectory(dir=run.path, prefix="art-lop-ke-") as temporary:
        folder = Path(temporary)
        for job in plan["jobs"]:
            if job["kind"] != "reference" or run.job_status(plan, job) == "Đã duyệt":
                continue
            name = job["title"]
            if name in DIRECT_REFERENCES:
                source = art / f"{DIRECT_REFERENCES[name]}.png"
            elif name in SUPPORTING_REFERENCES:
                source = extract_panel(art / "vai-phu-model-sheet.png", folder / f"{job['id']}.png",
                                       3, 1, SUPPORTING_REFERENCES[name])
            else:
                raise StoryError(f"Cần ảnh mẫu đã duyệt cho {name}.")
            run.import_image(job["id"], source, "imagegen-lop-ke")
            run.approve_image(job["id"])
            print("Đã duyệt mẫu", name)

        for job, panel in zip(shots, PANELS):
            if run.job_status(plan, job) == "Đã duyệt":
                continue
            if panel is None:
                source = art / "hoa-qua-son-trong-suy-nghi.png"
            else:
                sheet, index = panel
                source = extract_panel(art / f"{SHEETS[sheet]}.png", folder / f"{job['id']}.png", 2, 2, index)
            run.import_image(job["id"], source, "imagegen-lop-ke")
            run.approve_image(job["id"])
            print("Đã duyệt ảnh", job["id"], job["title"])


if __name__ == "__main__":
    main()

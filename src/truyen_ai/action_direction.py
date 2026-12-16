"""Pace visual beats without touching the approved words, voice or pauses."""
from itertools import groupby
import math

from .environment import ACTIVE

# Indicative shot length. Short utterances and limited word boundaries take precedence.
PACE = dict(dialogue=6.8, thought=7.6, explore=4.3, chase=2.9, combat=2.8, power=3.4, climax=2.6, aftermath=4.3)
MIN_HOLD = 2.0
PHASE = {
    "build": "Thiết lập khoảng cách và hướng chuyển động, góc rộng có tiền cảnh, sức căng trước biến cố.",
    "rush": "Bứt tốc. Đường chéo, góc thấp hoặc cao, phối cảnh mạnh, quần áo và hạt bụi trễ theo quán tính.",
    "peak": "Khoảnh khắc quyết định tràn khung. Đọc rõ trọng tâm, tương phản mạnh, thấy phản ứng của cả không gian.",
    "echo": "Hậu quả khác hẳn khoảnh khắc trước. Đổi cỡ máy, chỉ rõ vị trí mới, vật liệu dịch chuyển và dấu vết còn lại.",
    "pause": "Cho khán giả đọc biểu cảm, giữ dấu vết đã hình thành, hiệu ứng nhất thời lắng dần.",
}
GUIDE = """Dàn cảnh theo kind, intent, environment, performance và phase của từng beat. Đây là cùng
một diễn biến, không minh họa máy móc từng mảnh câu. Dùng full_text để hiểu ngữ nghĩa. Tôn trọng mốc
không gian và hướng tương đối, thay đổi vị trí, độ cao, khoảng cách, phối cảnh và cỡ cảnh có động cơ.
Tránh lặp góc ngang hoặc đứng thủ đối diện. Gợi ý góc máy tĩnh trong script không khóa cảnh hành động.
Trong action mô tả khoảnh khắc duy nhất gồm đường chuyển động, trọng tâm, quán tính, kết quả nhìn thấy
ở nhân vật và môi trường, hiệu ứng có nguồn. Ở cao trào cần khác biệt rõ về tỷ lệ, đường tốc độ và lực.
Không dùng ánh sáng nền thay cho hiệu ứng. Bụi, sóng áp lực, vệt chuyển động phải có hướng, không che
mặt hay tạo thêm chi. Chỉ dùng hiệu ứng phù hợp thể loại, không tự đặt phép, người hay sự kiện mới.
Khi trở về nội tâm, giữ hậu quả nhưng cho chuyển động lắng xuống. Không ràng buộc góc của hình trước.
"""
CHECK = """Đối chiếu cả chuỗi về chuyển động, lực, phản ứng, hiệu ứng có nguồn, thay đổi cỡ cảnh và dấu
vết còn lại. Sửa nhịp động nếu chỉ đổi tay, lặp góc ngang hoặc dùng ánh sáng nền thay cho diễn biến.
Phân biệt địa hình ổn định với trạng thái đã đổi theo environment. Không xóa nối tiếp vật lý.\n"""
NEGATIVE = ("Tránh dáng chụp ảnh, hai vai đứng làm động tác tại chỗ, lặp thế và góc máy, mất trọng lượng, "
            "nền bất động khi chịu tác động, ánh sáng vô cớ, dư ảnh thành bản sao, thừa chi, nhiễu che mặt.")


def _split(unit, density):
    duration = unit["seconds"]
    words = unit["text"].split()
    kind = unit["kind"]
    pace = PACE[kind]
    if kind in ACTIVE:
        pace *= {"compact": 1.32, "intense": .82}.get(density, 1)
    count = max(1, min(len(words)//3, math.floor(duration / pace + .5), 8))
    if kind in ACTIVE:
        # Budget for the shortest whole-word partition, not just the average.
        # Never shorten a naturally brief line by splitting it again.
        while count > 1 and duration * (len(words)//count) / len(words) < MIN_HOLD:
            count -= 1
    if kind not in ACTIVE and duration <= pace * 1.3:
        count = 1
    cuts = [round(len(words) * n/count) for n in range(count+1)]
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        start, end = unit["start"], unit["end"]
        lo = start if not a else start + (end-start) * a/len(words)
        hi = end if i == count-1 else start + (end-start) * b/len(words)
        yield dict(unit, beat=unit["beat"] if not i else f"{unit['beat']}-a{i+1:02d}",
                   full_text=unit["text"], text=" ".join(words[a:b]), start=lo, end=hi,
                   # Only the first cut enters the new setting. Later poses need the previous picture.
                   environment_reset=bool(not i and unit.get("environment_reset")),
                   seconds=duration*(b-a)/len(words), continuous=unit["continuous"] or bool(i))


def pace(units, density="normal"):
    output = []
    for _, grouped in groupby(units, key=lambda row: row["section"]):
        rows = [part for unit in grouped for part in _split(unit, density)]
        count = len(rows)
        active = rows[0]["kind"] in ACTIVE
        for i, row in enumerate(rows):
            phase = "pause"
            if active:
                phase = ("peak" if count == 1 or i == max(1, count-2) else
                         "echo" if i == count-1 else "build" if i == 0 else "rush")
                if 0 < i < count-3 and count >= 6:
                    phase = ("build", "rush", "peak", "echo")[i % 4]
            presentation = {"peak": "splash", "echo": "full", "build": "full", "rush": "rapid"}.get(phase, "page")
            row.update(seconds=round(row["seconds"], 6), phase=phase, direction=PHASE[phase], presentation=presentation)
        if active and count >= 4:
            pair = "split" if rows[0]["kind"] in {"combat", "power"} else "diagonal"
            for row in rows[:2]:
                if row["phase"] in ("build", "rush"):
                    row["presentation"] = pair
        output.extend(rows)
    return output


def cue(unit):
    motion = {k: unit[k] for k in ("kind", "phase", "intent", "direction", "presentation")}
    if unit.get("residue"):
        motion["residue"] = unit["residue"]
    return motion


def brief(scene):
    if not (motion := scene.get("motion")):
        return ""
    lines = [motion["intent"], motion["direction"]]
    if motion.get("residue"):
        lines.append("Giữ dấu tích của nhịp trước nếu lọt vào góc nhìn. Không lặp lại hiệu ứng tức thời. "
                     + motion["residue"])
    if motion["kind"] in ACTIVE:
        lines += [f"{a['name']} · {role['movement']} {role['effects']} {role['limits']}"
                  for a in scene["cast"] if (role := scene.get("performance", {}).get(a.get("form")))]
        lines.append("Chỉ vẽ thời điểm đang mô tả. Vệt chuyển động, phản lực, vật liệu, không khí phải "
                     "ăn theo trọng tâm ảnh. Không sao chép dáng và góc máy từ ảnh trước.")
        if not scene.get("combat") and motion["phase"] == "peak":
            lines.append("Khung cao trào tràn trang. Hiệu ứng mực phải đọc được ở cỡ thumbnail. Tại tâm chuyển động "
                         "cho nét sáng vỡ hình răng cưa tương phản đen trắng, vệt tốc độ vuốt nhọn và ánh phản "
                         "trên vật liệu. Với cảnh kỳ ảo có va chạm, tạo sóng áp lực mạnh uốn cong lớp không khí, "
                         "hất bụi và mảnh vụn tỏa thành cung lớn có hướng, rõ hơn cả ánh nền. Tất cả là thủ pháp "
                         "đồ họa, không thêm năng lực. Để nét mặt, tư thế và tâm điểm rõ ràng.")
    if scene.get("combat"):
        from . import combat
        lines.append(combat.brief(scene))
    return "\n".join(lines)


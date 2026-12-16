"""Beat-local cast duties, severity and progress for directed Studio v8 frames."""
import re

from .contracts import obj, array
from .store import json_text

GROUP = re.compile(r"^(?:tập thể|đoàn người|đoàn quân|đám|bầy|đội quân|chúng|dân chúng|quần chúng|"
                   r"nhóm|đông đảo|nhiều|đám đông|crowd|group of|spectators|onlookers)\b",re.I)
EXTRA = re.compile(r"^(?:bóng người|người qua đường|quần chúng vô danh|người nền|extras?|passersby)\b",re.I)
DISTANT = re.compile(r"\b(?:làm nền|thoáng ở xa|bóng mờ ở xa|chỉ làm nền|background extra)\b",re.I)
CROWD = re.compile(r"đám đông|tập thể|quần chúng|đội hình|vòng sau|hai cánh|cánh (?:trái|phải)|"
                   r"\d+ (?:người|đầu|vai phụ)|crowd|formation|headcount|extras|spectators",re.I)
INTRUDER = re.compile(r"ngoài kịch bản|ngoài danh sách|chép từ mẫu|sai nhân vật|nhân vật lạ|"
                      r"vai lạ|thêm vai|wrong character|uninvited|intruder",re.I)

PRIORITY = """Thứ tự ưu tiên cho khung này
Bắt buộc giữ đúng lời và sự kiện, yêu cầu tác giả, tạo hình đã duyệt theo thời kỳ, diễn biến và trục đã thiết lập.
Nhân vật chính cần đúng nhận diện, trang phục, hình thể, hành động và cảm xúc. Vai phụ cần đúng người,
vị trí tương quan, hành động và trạng thái. Nhân vật nền chỉ làm nền. Không thêm người nhận diện được
ngoài danh sách. Mọi vai nhìn rõ đều phải tự nhiên, không biến dạng. Không lấy người hay đồ vật từ mẫu
nét vẽ, ảnh nền hoặc mốc liên kết trừ khi chính họ có mặt theo nhịp này.
Gợi ý mỹ thuật của máy gồm cỡ cảnh, góc máy, khoảng cách và vi chỉnh động tác. Có thể đổi nếu không
trái yêu cầu tác giả, lời, sự kiện, vị trí có nghĩa và mạch hình đã xác lập."""
COLLECTIVE = """Nhóm quần chúng phải đúng thành phần, quy mô và hành động tập thể. Giữ quân số của sự kiện.
Chỉ yêu cầu đếm rõ từng người khi tác giả hoặc tình tiết cần nhìn đủ từng người. Cho phép khuất tự nhiên,
người ngoài góc máy, cụm xa nhỏ dần và hướng mặt cá nhân khác nhau nếu vẫn đọc được hành động chung.
Chia cánh, số người từng hàng, khe hở, hướng cằm và thứ tự từng vai vô danh do máy đặt ra chỉ là gợi ý.
Không suy diễn thiếu người từ số đầu thấy được. Nếu toàn cảnh cho thấy rõ sai quy mô, thiếu người có vai
trò, xuất hiện nhân vật lạ hoặc hành động chung sai thì vẫn phải chặn."""
REVIEW = """Đây là quy tắc phân xử cuối cùng. Phân biệt chi tiết máy tự đặt với điều kiện của tác giả.
Gán origin cho mỗi lỗi theo căn cứ, root theo nguyên nhân gốc xuyên các lần sửa.
Chỉ dùng origin artistic cho khác biệt thẩm mỹ vô hại, đưa vào notes và loại khỏi prompt sửa.
Chỉ dùng root crowd cho cách bố trí, hướng nhìn hay ước lượng số người trong đám đông.
Nhân vật lạ, nhầm người, thiếu vai cụ thể luôn là identity, không dùng crowd. Đừng dùng identity cho
việc không đếm rõ người bị khuất. Đối chiếu GỐC là lời kể và chỉ dẫn có nguồn, không lấy phương án
sửa trước hoặc bố cục đề xuất làm chứng cứ. Khi có mâu thuẫn nêu đúng chi tiết thấy được và hậu quả."""
ROOTS = ("crowd","identity","anatomy","accessory","continuity","story","location","pose","clarity","other")
SOURCES = ("author","story","world","continuity","technical","artistic")


def classified(schema):
    fields = dict(schema["properties"])
    row = fields["issues"]["items"]["properties"]
    fields["issues"] = array(obj(**row,root={"type":"string","enum":list(ROOTS)},
                                 origin={"type":"string","enum":list(SOURCES)}))
    return obj(**fields)


def roles(scene):
    lines = scene.get("lines",[])
    active = {str(l.get("speaker","")).casefold() for l in lines}
    spoken = " ".join(l.get("text","") for l in lines).casefold()
    result = []
    for a in scene.get("cast",[]):
        name = a["name"]
        direct = name.casefold() in active or name.casefold() in spoken
        if not direct and (EXTRA.search(name) or DISTANT.search(a.get("blocking",""))):
            role = "nền"
        elif GROUP.search(name) or GROUP.search(a.get("body","")):
            role = "quần chúng"
        elif direct or len(scene["cast"])==1 or re.search(r"tiền cảnh|trung tâm|chủ thể chính",a.get("blocking",""),re.I):
            role = "chính"
        else:
            role = "phụ"
        result.append(dict(name=name,role=role))
    return result


def brief(scene,item,manual=False):
    cast = roles(scene)
    grouped = any(a["role"] in {"quần chúng","nền"} for a in cast)
    required = dict(lines=[l["text"] for l in scene.get("lines",[])],cast=cast,
                    offscreen=scene.get("offscreen",[]),manual=bool(manual or item.get("custom_prompt") or
                    scene.get("shot_override") or item.get("layout_file")))
    if scene.get("event"):
        required["event"] = scene["event"]
    guide = PRIORITY + ("\n"+COLLECTIVE if grouped else "")
    if required["manual"]:
        guide += "\nChỉ dẫn thủ công và phác thảo là ràng buộc. Không tự giản lược yêu cầu này."
    return dict(required=required,artistic=["camera","blocking","spacing"],grouped=grouped,guide=guide)


def instructions(policy):
    return policy["guide"]+"\nLời và phân vai của nhịp này, không chép chữ lên ảnh\n"+json_text(policy["required"])


def classify(issue,row,policy):
    """Only explicit, non-narrative camera/blocking variations can be advisory."""
    root = row.get("root",row["code"])
    origin = row.get("origin","technical")
    if row["code"] in ("identity","anatomy","accessory","event"):
        root = row["code"]
    if INTRUDER.search(row["message"]) and root not in ("anatomy","accessory","event"):
        root = "identity"
    if root in ("identity","anatomy","accessory","event"):
        issue.update(severity="error",impact=10)
    elif (origin=="artistic" and not policy["required"]["manual"] and row["code"] in ("staging","acting")
          and (root=="pose" or root=="crowd" and policy["grouped"])):
        issue.update(advisory=True,severity="warning",impact=2)
    issue.update(root=root,origin=origin)


def root(issue):
    # Migrate reports predating structured root labels, never count duplicate symptoms twice.
    message = issue.get("message",issue.get("evidence",""))
    code = issue.get("cause",issue.get("code","other"))
    if code in ("anatomy","accessory","event"):
        return code
    if INTRUDER.search(message):
        return "identity"
    if issue.get("root"):
        return issue["root"]
    if code in ("staging","acting","identity") and CROWD.search(message):
        return "crowd"
    return {"acting":"pose","staging":"pose","background":"location"}.get(code,code)


def severity(rows):
    scores = {}
    for row in rows:
        if row.get("advisory"):
            continue
        key = root(row)
        scores[key] = max(scores.get(key,0),row.get("impact") or 10)
    # Protect named cast, visible anatomy and story before any composition preference.
    critical = sum(v for k,v in scores.items() if k in ("anatomy","identity","accessory","story","event","continuity"))
    return (critical,max(scores.values(),default=0),sum(scores.values()))


def progress(history,current):
    """Measure improvement against the global best, not the previous redraw."""
    best = None
    stale = 0
    for findings in [h.get("findings",[]) for h in history]+[current]:
        if not findings:
            continue
        score = severity(findings)
        if best is None or score<best:
            best,stale = score,0
        else:
            stale += 1
    return stale


def strategy(item,findings):
    prior = item.get("directorHistory",[])
    if progress(prior,findings)>=1:
        return ("Giản lược bố cục. Đổi cách kể bằng góc gần hoặc qua vai, lớp xa và khuất tự nhiên. "
                "Bỏ chi tiết tự đặt về từng cá thể, giữ quy mô, vai chính và sự kiện. Không chia thêm hàng, "
                "đếm từng cụm hay thêm ràng buộc. Không tách khung chỉ vì khó vẽ.")
    return ("Đổi góc máy hoặc bố cục để khắc phục nguyên nhân còn tồn tại sau sửa trực tiếp. "
            "Không lặp phương án cũ hay thêm ràng buộc vị trí không có trong lời.")


def review_description(request, scene):
    """Remove only machine-authored crowd geometry from the review copy."""
    policy = request["framePolicy"]
    text = request["prompt"]
    if policy["required"]["manual"] or not policy["grouped"]:
        return text
    # Preserve the actual beat, screen axis, cast, state, wardrobe, and overrides.
    parts = scene["shot"]
    for a,role in zip(scene["cast"],policy["required"]["cast"]):
        if role["role"] in ("quần chúng","nền") and a.get("blocking"):
            parts = parts.replace(a["blocking"],"Đối chiếu vai trò và hành động chung theo lời và nhịp.")
    # Only relax a generated crowd arrangement. Preserve all narrative changes as context.
    if scene.get("change") and CROWD.search(scene["change"]):
        parts = parts.replace("Diễn biến · "+scene["change"],
                              "Nhịp cần đọc, cách chia hàng chỉ để tham khảo · "+scene["change"])
    return text.replace(scene["shot"],parts,1)


def blocked(item,findings):
    history = item.get("directorHistory",[])
    if not findings:
        return False
    stale = progress(history,findings)
    # A genuinely better outcome on a recurring defect merits a new trial, even
    # if the previous round had a different critical defect.
    roots = {root(f) for f in findings}
    matching = [severity(h["findings"]) for h in history
                if {root(f) for f in h.get("findings",[])}==roots]
    if matching and severity(findings)<min(matching):
        return False
    return stale>=2

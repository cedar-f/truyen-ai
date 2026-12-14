"""Starting profiles for Studio tasks. The connected catalog decides availability."""

QA_MODEL = "cx/gpt-6.3-astra"
QA_EFFORT = "xhigh"
QA = {"models": (QA_MODEL,), "effort": QA_EFFORT}
FAST = ("gpt-6.2-sol", "gpt-6.1-sol", "gpt-6-sol")
WRITING = ("gpt-6.2-astra", *FAST)

MODEL_SUGGESTIONS = {
    "read": {"models": FAST, "effort": "medium", "reason": "Thử Vừa cho đoạn rõ người nói và trình tự. Dùng Cao cho hồi tưởng và lời kể lồng nhau."},
    "write": {"models": WRITING, "effort": "high", "reason": "Ưu tiên giữ động cơ, chủ ngữ, giọng nhân vật và lời bình có căn cứ."},
    "review": {**QA, "reason": "Đối chiếu kịch bản với nguồn, người nói và mốc truyện."},
    "approve-script": {**QA, "reason": "Hồ sơ đề xuất dành cho lượt sửa bằng AI. Khi tự duyệt, dùng bản xem của Studio."},
    "art": {"models": WRITING, "effort": "high", "reason": "Dựng nhịp ảnh, nguồn hồi tưởng và bố trí trước khi sinh ảnh."},
    "approve-characters": {**QA, "reason": "Đối chiếu nhận diện, ngoại trang và phụ kiện với mẫu gốc."},
    "approve-sets": {**QA, "reason": "Kiểm tra mốc nền và ánh sáng của bối cảnh."},
    "gemini": {**QA, "reason": "Đối chiếu từng khung với kịch bản và ảnh tham chiếu."},
    "ai": {"models": FAST, "effort": "medium", "reason": "Điều chỉnh theo mức độ khó trong mô tả công việc."},
    "project": {"label": "Hồ sơ đã duyệt", "reason": "Studio lấy hồ sơ đã lưu theo bộ truyện."},
    "chapter": {"label": "Theo Flow 2", "reason": "Dùng cấu hình của mỗi bước trong chương."},
    "handoff": {"label": "Studio", "reason": "Ghi lại phiên bản và trạng thái của chương."},
    "voice": {"label": "Piper hoặc Vbee", "reason": "Tạo trên máy hoặc nhập giọng đã thu từ Vbee."},
    "render": {"label": "FFmpeg", "reason": "Ghép ảnh, audio và phụ đề trên máy."},
    "approve-video": {"label": "Duyệt bản xem", "reason": "Kiểm tra hình, tiếng và phụ đề trong video."},
    "manual": {"label": "Duyệt thủ công", "reason": "Bạn quyết định theo mô tả của bước."},
}

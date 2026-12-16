"""Per-shot evidence outside the plan hash. Files are immutable, reviews are append-only."""
from PIL import Image
from . import frame_policy, visual_locks
from .store import StoryError, digest, json_text, read_json, write_json


def path(run,plan,tag):
    scene = next(s for s in plan["scenes"] if s["scene_id"]==tag)
    lines = [(l["id"],l.get("start"),l.get("end")) for l in scene["lines"]]
    key = digest(json_text([plan["script_hash"],tag,lines,plan.get("style_hash")]))
    return run.path/"studio"/"frame-history"/(key+".json")


def record(run,plan,item,stage,report):
    if item["kind"]!="shot" or not plan.get("continuity") or not item.get("file"):
        return
    file = path(run,plan,item["id"])
    history = read_json(file) if file.exists() else []
    event = dict(file=item["file"],round=len(item.get("directorHistory",[])),
                 stage=stage,report=report)
    if not history or history[-1]!=event:
        write_json(file,[*history,event])


def table(run,plan,tag):
    from .reader import versions
    from .studio_state import media_url
    item = run.job(plan,tag)
    if item["kind"]!="shot" or not plan.get("continuity"):
        raise StoryError("Chọn khung truyện trong Studio v8.")
    ledger = path(run,plan,tag)
    reports = {}
    for h in item.get("directorHistory",[]):
        reports[h["file"]] = dict(source="Lịch sử Director",issues=h.get("findings",[]))
    for event in read_json(ledger) if ledger.exists() else []:
        report = event["report"]
        if report.get("error"):
            continue
        if event["stage"]=="director":
            issues = [i for i in report["issues"] if i["impact"]>=7]
            reports[event["file"]] = dict(source="Director",issues=issues)
        else:
            reports[event["file"]] = dict(source="QA",issues=[i for i in report["issues"] if not i.get("advisory")])
    rows = []
    for f in versions(run,tag):
        report = reports.get(f)
        score = frame_policy.severity(report["issues"]) if report else None
        rows.append(dict(file=f, image=media_url(f), current=item["file"]==f,
                         source=report["source"] if report else "Chưa có báo cáo lưu riêng",
                         issues=[i.get("message",i.get("evidence","")) for i in report["issues"]] if report else [],
                         score=score))
    rows.sort(key=lambda r:(r["score"] is None,r["score"] or (),not r["current"]))
    return rows


def choose(run,body):
    """An explicit viewer decision is distinct from an AI pass. Never unlock a sealed shot."""
    from . import continuity
    with run.store.image_lock(run.story_id):
        plan = run.plan()
        tag = body.get("id")
        item = run.job(plan,tag)
        if (item["kind"]!="shot" or not plan.get("continuity") or item.get("approved") or
                visual_locks.director_locked(item) or run.image_plan_hash(plan)!=body.get("revision")
                or plan["script_hash"]!=digest(json_text(run.script())) or not run.style_matches(plan)
                or run.approved()["script_hash"]!=plan["script_hash"]):
            raise StoryError("Khung đã chốt hoặc kế hoạch thay đổi. Hãy tải lại.")
        if run.job_status(plan,item) not in {"Chờ duyệt","Cần tạo lại"}:
            raise StoryError("Cần đủ mốc và mẫu đã duyệt trước khi chốt khung.")
        file = body.get("file")
        if not any(r["file"]==file for r in table(run,plan,tag)):
            raise StoryError("Chọn một phiên bản đã lưu của đúng khung.")
        asset = run.store.asset(file)
        if asset.resolve().parent != (run.path/"assets").resolve():
            raise StoryError("Tệp ảnh không thuộc chương này.")
        with Image.open(asset) as im:
            size = list(im.size)
            im.verify()
        item.pop("image_repair",None)
        item.pop("needs_regeneration",None)
        item.update(file=file,size=size,origin="viewer",image_basis=run.shot_basis(plan,item))
        run._mark_image_approved(plan,item)
        continuity.seal(item,"viewer")
        write_json(run.path/"image-jobs.json",plan)
        return dict(id=tag)

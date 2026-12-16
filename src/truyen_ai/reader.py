"""Non-destructive reader edits. Original art, line IDs and voice tracks are immutable."""
from __future__ import annotations

import re
import wave
from io import BytesIO
from uuid import uuid4

from PIL import Image, ImageOps, UnidentifiedImageError

from .store import StoryError, digest, read_json, write_json, write_bytes
from . import continuity, sequence_review, visual_locks

IMAGE_EXT = {".png",".jpg",".jpeg",".webp"}


def words(lines):
    return sum(len(line["text"].split()) for line in lines)


def suggested(lines):
    count = words(lines)
    if count < 2:
        return 0
    tokens = [w for line in lines for w in line["text"].split()]
    def penalty(i):
        end = tokens[i-1][-1]
        return abs(i/count-.5) - (.25 if end in ".!?…" else .14 if end in ",—" else 0)
    return min(range(1,count),key=penalty)


def partition(lines, cut):
    if type(cut) is not int or not 0<cut<words(lines):
        raise StoryError("Chọn điểm tách bên trong lời kể của ảnh.")
    left,right = [],[]
    for line in lines:
        tokens = line["text"].split()
        if cut<=0:
            right.append(line)
        elif cut>=len(tokens):
            left.append(line)
        else:
            ratio = cut/len(tokens)
            lo,hi = line.get("start",0),line.get("end",1)
            mid = lo+(hi-lo)*ratio
            seconds = line.get("seconds",len(tokens)/3)
            left.append(dict(line,text=" ".join(tokens[:cut]),start=lo,end=mid,seconds=seconds*ratio))
            right.append(dict(line,text=" ".join(tokens[cut:]),start=mid,end=hi,seconds=seconds*(1-ratio)))
        cut -= len(tokens)
    return left,right


def frame_rows(plan):
    shots = {j["id"]:j for j in plan["jobs"] if j["kind"]=="shot"}
    return [dict(id=t,base=t,source=s.get("source_scene_id",t),file=shots[t]["file"],lines=s["lines"])
            for s in plan["scenes"] for t in (s["scene_id"],)]


def locate(rows,tag):
    for i,r in enumerate(rows):
        if r["id"]==tag:
            return i
    raise StoryError("Khung đã thay đổi, hãy nạp lại trước khi sửa.")


def neighbors(rows,index):
    return [i for i in (index-1,index+1) if 0<=i<len(rows) and rows[i]["source"]==rows[index]["source"]]


def operate(rows,entry):
    i = locate(rows,entry["id"])
    row = rows[i]
    action = entry["action"]
    if action=="replace":
        row.update(file=entry["file"],edited=True)
    elif action=="insert":
        a,b = partition(row["lines"],entry["cut"])
        new = dict(row,id=entry["new"],file=entry["file"],edited=True)
        pair = [new,row] if entry["before"] else [row,new]
        pair[0]["lines"],pair[1]["lines"]=a,b
        rows[i:i+1] = pair
        return new["id"]
    elif action=="delete":
        valid = neighbors(rows,i)
        if not valid:
            raise StoryError("Đây là ảnh duy nhất của cảnh. Hãy thay ảnh để giữ trọn lời kể.")
        j = valid[-1] if entry.get("toNext") else valid[0]
        receiver = rows[j]
        receiver["lines"] = row["lines"]+receiver["lines"] if j>i else receiver["lines"]+row["lines"]
        rows.pop(i)
        return receiver["id"]
    else:
        raise StoryError("Thao tác biên tập không hợp lệ.")
    return row["id"]


def timeline(plan):
    rows = frame_rows(plan)
    for entry in plan.get("reader_edits",[]):
        operate(rows,entry)
    return rows


def project(plan):
    if not plan.get("reader_edits"):
        return plan
    scenes = {s["scene_id"]:s for s in plan["scenes"]}
    jobs = {j["id"]:j for j in plan["jobs"]}
    result = dict(plan,scenes=[],jobs=[j for j in plan["jobs"] if j["kind"]!="shot"])
    for row in timeline(plan):
        source = scenes[row["base"]]
        length = sum(l.get("seconds",len(l["text"].split())/3) for l in row["lines"])
        result["scenes"].append(dict(source,scene_id=row["id"],lines=row["lines"],duration=length))
        result["jobs"].append(dict(jobs[row["base"]],id=row["id"],file=row["file"],duration=length))
    return result


def versions(run,base):
    if not re.fullmatch(r"[\w-]+",base):
        return []
    return [run.store.relative(f) for f in sorted((run.path/"assets").glob(base+"-*"),
            key=lambda f:f.stat().st_mtime_ns,reverse=True)
            if f.suffix.lower() in IMAGE_EXT and re.fullmatch(re.escape(base)+r"-(?:edit-)?[\da-f]{12}",f.stem)]


def save_variant(run,base,raw):
    try:
        with Image.open(BytesIO(raw)) as src:
            if src.format not in ("PNG","JPEG","WEBP") or src.width*src.height>42_000_000:
                raise StoryError("Cần ảnh PNG, JPEG hoặc WebP dưới 42 megapixel.")
            im = ImageOps.exif_transpose(src).convert("RGB")
            stream = BytesIO()
            im.save(stream,format="PNG")
    except (OSError,UnidentifiedImageError,Image.DecompressionBombError) as exc:
        raise StoryError("Không đọc được ảnh đã chọn.") from exc
    data = stream.getvalue()
    filename = run.path/"assets"/(base+"-edit-"+digest(data)[:12]+".png")
    if not filename.exists():
        write_bytes(filename,data)
    return run.store.relative(filename)


def require(run,body):
    plan = run.plan()
    if not plan.get("direction") or run.image_plan_hash(plan)!=body.get("revision"):
        raise StoryError("Bản dựng vừa thay đổi. Nạp lại Đọc truyện.")
    if run.pending_images(plan):
        raise StoryError("Chờ chốt xong các ảnh trước khi biên tập.")
    return plan


def apply(run,body,raw=None):
    with run.store.image_lock(run.story_id):
        plan = require(run,body)
        log = plan.setdefault("reader_edits",[])
        op = body.get("action")
        rows = timeline(plan)
        if op=="undo":
            if not log:
                raise StoryError("Không còn thao tác để hoàn tác.")
            last = log.pop()
            focus = last["id"]
            if not log:
                plan.pop("reader_edits")
        else:
            i = locate(rows,body.get("id"))
            row = rows[i]
            entry = dict(id=row["id"],action=op,base=row["base"],original=row["file"])
            if op in ("insert","replace"):
                if raw is not None:
                    file = save_variant(run,row["base"],raw)
                else:
                    file = body.get("file")
                    if file not in versions(run,row["base"]):
                        raise StoryError("Chọn một ảnh đã lưu của khung này.")
                entry.update(file=file,anchor=body.get("anchor") in (True,"1"))
                if op=="insert":
                    try:
                        cut = int(body.get("cut") or suggested(row["lines"]))
                    except (ValueError,TypeError):
                        raise StoryError("Điểm chia lời không hợp lệ.")
                    entry.update(new="edit-"+uuid4().hex[:12],before=body.get("before") in (True,"1"),cut=cut)
            if op=="delete":
                entry.update(toNext=body.get("toNext") in (True,"1"))
            focus = operate(rows,entry)
            log.append(entry)
        edited = project(plan)
        sequence_review.verify_coverage(run,edited)
        if any(not run.store.asset(j["file"]).is_file() for j in edited["jobs"] if j["kind"]=="shot"):
            raise StoryError("Thiếu ảnh trong bản dựng. Hãy chọn lại phiên bản.")
        write_json(run.path/"image-jobs.json",plan)
        return dict(id=focus,revision=run.image_plan_hash(plan))


def duration_rows(run,plan,audio):
    from .media import audio_lines,match_audio,RATE,FPS,SCENE_GAP,action_lines,action_cut
    durations = {}
    if audio:
        for line in audio_lines(run):
            path = match_audio(run,audio,line)
            if path:
                with wave.open(str(path),"rb") as wav:
                    durations[line["id"]]=wav.getnframes()
    frames = project(plan)["scenes"]
    timed = action_lines(frames)
    pos = last = 0
    tick = RATE//FPS
    for i,s in enumerate(frames):
        first = pos
        exact = True
        for line in s["lines"]:
            if line["id"] in durations:
                count = durations[line["id"]]
                pos += round(count*line.get("end",1))-round(count*line.get("start",0))
            else:
                exact = False
                pos += round(RATE*line.get("seconds",len(line["text"].split())/3))
            if line.get("end",1)==1:
                pos += round(RATE*line.get("pause_ms",200)/1000)
        boundary = i+1==len(frames) or frames[i+1].get("source_scene_id")!=s.get("source_scene_id")
        end = (pos+SCENE_GAP+tick-1)//tick if boundary else round(pos/tick)
        if exact and s["scene_id"] in timed and line.get("end",1)<1 and not boundary:
            end = action_cut(last,end,first,durations[line["id"]],line,*timed[s["scene_id"]])
        end = max(last+1,end)
        yield (end-last)/FPS,exact
        last = end
        if boundary:
            pos = last*tick


def view(run,plan,audio):
    from .studio_state import media_url
    if not plan or not plan.get("direction"):
        return {}
    reverse = {}
    for t,edges in plan.get("continuity",{}).get("edges",{}).items():
        for e in edges:
            if e["chapter"]==run.number:
                reverse.setdefault(e["id"],[]).append(t)
    # Index dependencies from already planned later chapters without loading their image libraries.
    for folder in (run.path.parent).glob("*/studio/links-v8.json"):
        if folder.parent.parent==run.path:
            continue
        index = read_json(folder)
        for t,edges in index["edges"].items():
            for e in edges:
                if e["chapter"]==run.number:
                    reverse.setdefault(e["id"],[]).append(str(index["chapter"])+"/"+t)
    frames = timeline(plan)
    result = []
    decisions = {}
    for i,(row,(secs,exact)) in enumerate(zip(frames,duration_rows(run,plan,audio))):
        tag = row["base"]
        decision = run.path/"studio"/"director"/(tag+".json")
        if decision.exists():
            saved = read_json(decision)
            if saved.get("file")==row["file"]:
                decisions[tag] = saved.get("result")
        targets = neighbors(frames,i)
        result.append(dict(id=row["id"],base=tag,image=media_url(row["file"]),text=" ".join(
            l["text"] for l in row["lines"]),seconds=round(secs,3),exact=exact,edited=row.get("edited",False),
            cut=suggested(row["lines"]),previous=i-1 in targets,following=i+1 in targets,
            affected=reverse.get(tag,[])))
    return dict(frames=result,history=[{k:v for k,v in e.items() if k in ("id","action","new","anchor")}
                    for e in plan.get("reader_edits",[])],decisions=decisions,
                preflight=plan.get("continuity",{}).get("preflight",{}))


def suggest(studio,run,body):
    """Return a candidate only. Applying the candidate is a separate explicit reader action."""
    from .model_suggestions import QA_MODEL,QA_EFFORT
    with studio.jobs.while_idle(run.story_id, all_jobs=True, allow_report=True):
        studio._require_image_router()
        plan = require(run,body)
        rows = timeline(plan)
        index = locate(rows,body.get("id"))
        row = rows[index]
        tag = row["base"]
        item = run.job(plan,tag)
        op = body.get("action")
        if op not in ("insert","replace"):
            raise StoryError("Chọn thay hoặc chèn ảnh.")
        flow,node,_ = studio._image_step(run,"shot",create=True)
        target = studio._video_size(flow)
        before = body.get("before") is True
        words_used = row["lines"]
        if op=="insert":
            words_used = partition(row["lines"],body.get("cut"))[0 if before else 1]
        instruction = str(body.get("instruction","")).strip()[:8000]
        if not instruction:
            raise StoryError("Nhập yêu cầu cho AI.")
        req = run.image_request(plan,item)
        files = {}
        if op=="replace":
            files[row["file"]]="Ảnh cần sửa"
        k = index if op=="replace" or before else index+1
        after = k+1 if op=="replace" else k
        if k:
            files.setdefault(rows[k-1]["file"],"Ảnh ngay trước")
        if after<len(rows):
            files.setdefault(rows[after]["file"],"Ảnh ngay sau")
        for ref in req["references"]:
            if ref["file"]:
                files.setdefault(ref["file"],ref["name"])
        source = "Chỉ chỉnh ảnh đầu tiên, giữ các phần đúng." if op=="replace" and body.get("patch") else (
            "Dựng một khung mới. Dùng hình kề để nối mạch, không chép nguyên bố cục.")
        labels = " · ".join(f"Ảnh {i+1} {v}" for i,v in enumerate(files.values()))
        prompt = (req["prompt"]+"\nBiên tập cuối. Dùng bảng ảnh sau thay cho số ảnh trong mô tả cũ. "+
            labels+"\n"+source+"\nLời ứng với ảnh này: "+" ".join(l["text"] for l in words_used)+"\n"+instruction)
        def perform(job):
            options = studio.provider.options(QA_MODEL,QA_EFFORT)
            with studio.image_batches.stage(job,tag,"generating"):
                result = job.model_call(studio.provider,dict(model=getattr(studio.provider,"image_model",options.get("model"))),
                    "Biên tập "+tag,lambda emit:studio.provider.generate_image(
                    prompt,options,[run.store.asset(f) for f in files],size=target,emit=emit,
                    timeout=studio._ai_timeout(run,job),cancel=job.cancel))
            variant = save_variant(run,tag,result["image"])
            job.update(value=dict(type="reader",variant=variant,frame=row["id"]))
            job.result_saved()
            return "Ảnh đề xuất đã lưu trong mục Phiên bản. Chọn Áp dụng để thay đổi bản dựng."
        return studio._image_job(run,flow,node,perform,tag=tag)

"""Upgrade an unfinished chapter without retiming speech or replacing unrelated artwork."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from itertools import groupby

from . import environment, location_bible as sites, location_upgrade, scene_art, sequence_review, spatial
from .scene_upgrade import _template
from .store import StoryError, write_json


def eligible(run, plan):
    direction = (plan or {}).get("direction",{})
    return (direction.get("version")==7 and direction.get("edition")=="7.6"
            and not (run.path/"published.json").exists() and not (run.path/"studio"/"candidate.json").exists()
            and any(j["kind"]=="shot" and not j["approved"] for j in plan["jobs"]))


def protection(run, plan):
    holds = set()
    by_tag = {s["scene_id"]:s for s in plan["scenes"]}
    for group in plan["scene_groups"].values():
        tag = group["background"]
        bg = plan["background_jobs"][tag]
        if (not bg.get("environment") or location_upgrade.protected(run,plan,bg) or group.get("edited")
                or any(location_upgrade.protected(run,plan,run.job(plan,t)) or by_tag[t].get("shot_override")
                       or by_tag[t].get("landmarks") or by_tag[t].get("recall",{}).get("mode")
                       for t in group["shots"])):
            holds.add(tag)
    return holds


def selected(plan, result, holds):
    decisions = {t:d for site in result.values() for t,d in site["sets"].items()}
    chosen = {t for t,d in decisions.items() if d["decision"]=="replace"}
    zones = {t:(key,index) for key,r in result.items() for index,z in enumerate(r["spaces"]) for t in z["scenes"]}
    source = {s["scene_id"]:s["source_scene_id"] for s in plan["scenes"]}
    uses = {}
    for g in plan["scene_groups"].values():
        uses.setdefault(g["background"],set()).update(zones[source[t]] for t in g["shots"])
    chosen.update(t for t,z in uses.items() if len(z)>1)
    allowed = chosen-holds
    # Respect locked successors across cuts in adjacent groups.
    while True:
        changed = {t for g in plan["scene_groups"].values() if g["background"] in allowed for t in g["shots"]}
        previous = {g["previous"] for g in plan["scene_groups"].values()
                    if g.get("previous") in changed and g["background"] not in allowed}
        blocked = {g["background"] for g in plan["scene_groups"].values() if previous.intersection(g["shots"])}
        if not blocked:
            break
        allowed -= blocked
    return allowed, sorted(chosen-allowed)


def split_zones(plan, chosen, by_tag, settings):
    groups = {}
    def zone(t):
        return settings[by_tag[t]["source_scene_id"]]["space"]
    for group in plan["scene_groups"].values():
        if group["background"] not in chosen:
            groups[group["id"]] = group
            continue
        for i, (_, part) in enumerate(groupby(group["shots"], key=zone)):
            tags = list(part)
            key = "canh-"+tags[0] if i else group["id"]
            if key in groups:
                raise StoryError("Trùng nhóm sau khi tách phân khu "+key)
            sub = dict(group,id=key,shots=tags)
            if i:
                sub.pop("previous",None)
                by_tag[tags[0]]["continuous"] = False
            groups[key] = sub
    plan["scene_groups"] = groups


def candidate(run, before, agent):
    plan = deepcopy(before)
    world = plan["direction"]["world"]
    result = spatial.plan(run,agent,world,run.scenes(run.approved()),before)
    spatial.attach(world,result)
    holds = protection(run,before)
    chosen, blocked = selected(plan,result,holds)
    by_tag = {s["scene_id"]:s for s in plan["scenes"]}
    settings = {s["id"]:s for s in world["scenes"]}
    split_zones(plan,chosen,by_tag,settings)
    groups = plan["scene_groups"]
    work = {}
    for group in groups.values():
        old = group["background"]
        row = settings[by_tag[group["shots"][0]]["source_scene_id"]]
        if old in chosen:
            space = row["space"]
            key = (old,sites.compact(space))
            work.setdefault(key,dict(space=space,members=[],place=world["places"][row["place"]["key"]]))
            work[key]["members"].extend(group["shots"])

    def restage(task):
        key, data = task
        return key,location_upgrade.restage(before,key[0],data["place"],agent,
                                             space=data["space"],members=data["members"])
    with ThreadPoolExecutor(max_workers=5) as pool:
        revised = dict(pool.map(restage,work.items()))
    library = scene_art.background_library(run)
    report = dict(revision=run.image_plan_hash(before), reviewed=sum(len(r["sets"]) for r in result.values()),
                  protected=sorted(holds), blocked=blocked, changed=[], retained=[], new=[], backgrounds={})
    camera_sets = {}
    for group in groups.values():
        old = group["background"]
        for t in group["shots"]:
            scene, item = by_tag[t], run.job(plan,t)
            setting = settings[scene["source_scene_id"]]
            space = setting["space"]
            if old not in chosen and (old in holds or item["file"]):
                # Retain the original review signature. A future redraw will use the new map.
                scene["retained_space"] = dict(space=space,place=setting["place"])
                report["retained"].append(t)
                continue
            env = dict(scene.get("environment",{}),space=space,place=setting["place"])
            if old in chosen:
                reply = revised[old,sites.compact(space)]
                env.update({k:reply[k] for k in ("area","landmarks","light","weather")})
                item["group"] = group["id"]
                edits = [e for e in reply["edits"] if e["tag"]==t]
                location_upgrade.revise_scene(scene,edits,env)
                if item["file"]:
                    item.update(replace_background_of=item["file"],file="",origin="",approved=False)
                    item.pop("replace_character_of",None)
                    item.pop("character_fix",None)
                    if "retained_art" in scene:
                        scene["character_art"] = scene.pop("retained_art")
                    report["changed"].append(t)
                else:
                    report["new"].append(t)
                for field in ("image_basis","image_repair","directorHistory","needs_regeneration",
                              "size","prompt_exec","continuity_anchor","prompt_format"):
                    item.pop(field,None)
                item.update(negative=scene["negative"],prompt=_template(run,plan,scene))
            else:
                scene.update(environment=env,layout=environment.describe(env))
                for line in scene["lines"]:
                    line["environment"] = env
                report["new"].append(t)
            key = old+"-"+sites.key(space["zone"],space["axis"])
            camera_sets.setdefault(key,dict(space=space,frames={}))["frames"][t] = scene["camera"]
        if old in chosen:
            first = by_tag[group["shots"][0]]
            env = first["environment"]
            group.update(variant=environment.variant(first),layout=environment.describe(env),environment=env,
                         staging=first["axis"],environment_reset=not group.get("previous"))
            scene_art.bind_background(run,plan,group,library)
            if group["background"]==old:
                raise StoryError("Nền đã đổi nhưng vẫn trỏ về bản trước.")
            mapped = report["backgrounds"].setdefault(old,[])
            if group["background"] not in mapped:
                mapped.append(group["background"])
    picks = spatial.views(agent,camera_sets)
    spatial.bind_views(run,plan,picks,library)
    report["views"] = picks
    plan["direction"]["edition"] = "7.7"
    plan["spatial_upgrade"] = report
    sequence_review.verify_coverage(run,plan)
    for t in report["retained"]:
        if run.shot_basis(plan,run.job(plan,t))!=run.shot_basis(before,run.job(before,t)):
            raise StoryError("Nâng cấp ảnh hưởng khung giữ lại "+t)
    return plan


def migrate(run,before,agent,job):
    if not eligible(run,before):
        return
    locks, held = sites.instructions(run), protection(run,before)
    revised = candidate(run,before,agent)
    report = revised["spatial_upgrade"]
    job.checkpoint(between_sections=True)
    with run.store.image_lock(run.story_id):
        current = run.plan()
        if (current!=before or not eligible(run,current) or sites.instructions(run)!=locks
                or protection(run,current)!=held):
            raise StoryError("Storyboard hoặc khóa thay đổi khi dựng mặt bằng. Tải lại trước khi tiếp tục.")
        backup = run.path/"versions"/("pre-v7.7-"+report["revision"][:16])/"image-jobs.json"
        if not backup.exists():
            write_json(backup,current)
        write_json(run.path/"image-jobs.json",revised)
    job.log(f"Studio 7.7 · Đối chiếu {report['reviewed']} nền, thay {len(report['backgrounds'])} nền, "
            f"chỉnh {len(report['changed'])} khung và áp dụng mặt bằng cho {len(report['new'])} khung mới.")
    job.result_saved()
    return report

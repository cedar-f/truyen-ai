"""Retain the findings and changes from each completed script review round."""
from time import time, time_ns

from .store import read_json, write_json


def _folder(chapter):
    return chapter / "versions" / "script-history"


def _save(chapter, entry):
    now = time_ns()
    write_json(_folder(chapter) / f"{entry['kind']}-{now}.json", {
        "id": str(now), "time": now / 1e9, **entry,
    })


def _findings(report):
    return [{**finding, "section": part["segment_id"]}
            for part in report.get("sections", []) for finding in part.get("issues", [])]


def _patch_edits(patches):
    return [
        {"section": patch["unit"][0], "scene": patch["unit"][1],
         "field": field, "before": before, "after": after}
        for patch in patches for field, (before, after) in patch["changes"].items()
    ]


def _legacy_reviews(chapter, report):
    if not report.get("sections"):
        return []
    path = chapter / "review.json"
    timestamp = path.stat().st_mtime if path.is_file() else time()
    qa = report.get("qa", {})
    current = qa.get("round", 1)
    rounds = qa.get("rounds") or [{"round": current}]
    rows = []
    for row in rounds:
        number = row["round"]
        rejected = row.get("rejected", False)
        kept = number == current and not rejected
        patches = qa.get("rejected", []) if rejected else [
            patch for patch in qa.get("ledger", []) if patch.get("round") == number
        ]
        rows.append({
            "id": f"legacy-{number}", "time": timestamp, "kind": "review", "round": number,
            "outcome": "rejected" if rejected else "applied" if number > 1 else "checked",
            "revision": report.get("script_hash", "") if kept else "",
            "issues": _findings(report) if kept else None,
            "changes": _patch_edits(patches),
            "message": qa.get("hold", "") if row is rounds[-1] else "",
        })
    if rows and all(row["issues"] is None for row in rows):
        rows.append({"id": "legacy-current", "time": timestamp, "kind": "review", "round": current,
                     "outcome": "checked", "revision": report.get("script_hash", ""),
                     "issues": _findings(report), "changes": [], "message": ""})
    return rows


def preserve_previous_review(chapter):
    """Import the report already on disk before its first replacement."""
    if any(_folder(chapter).glob("review-*.json")):
        return
    path = chapter / "review.json"
    if path.is_file():
        for row in _legacy_reviews(chapter, read_json(path)):
            _save(chapter, row)


def record_review(chapter, report, *, outcome="checked", number=None, message="", patches=(), job=""):
    _save(chapter, {
        "kind": "review", "outcome": outcome, "round": number or report.get("qa", {}).get("round", 1),
        "revision": report.get("script_hash", ""), "issues": _findings(report),
        "changes": _patch_edits(patches), "message": message, "job": job,
    })


def _field_edits(before, after, prefix=""):
    if before == after:
        return
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(before.keys() | after.keys()):
            yield from _field_edits(before.get(key), after.get(key), f"{prefix}.{key}" if prefix else key)
    elif isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        for index, (left, right) in enumerate(zip(before, after, strict=True), 1):
            yield from _field_edits(left, right, f"{prefix}.{index}")
    else:
        yield {"field": prefix or "Cảnh", "before": before, "after": after}


def record_edit(chapter, before, after, revision, *, repaired=False):
    old = {part["segment_id"]: part["scenes"] for part in before["sections"]}
    new = {part["segment_id"]: part["scenes"] for part in after["sections"]}
    changes = []
    for segment in sorted(old.keys() | new.keys()):
        original, updated = old.get(segment, []), new.get(segment, [])
        for index in range(max(len(original), len(updated))):
            left = original[index] if index < len(original) else None
            right = updated[index] if index < len(updated) else None
            changes.extend({"section": segment, "scene": index + 1, **row} for row in _field_edits(left, right))
    if changes:
        _save(chapter, {
            "kind": "edit", "outcome": "applied" if repaired else "edited",
            "revision": revision, "changes": changes,
        })


def history(chapter, current_report):
    rows = []
    for path in _folder(chapter).glob("*.json"):
        try:
            rows.append(read_json(path))
        except FileNotFoundError:
            continue
    if not any(row["kind"] == "review" for row in rows):
        rows.extend(reversed(_legacy_reviews(chapter, current_report)))
    return sorted(rows, key=lambda row: row["time"], reverse=True)

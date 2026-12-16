import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

from truyen_ai import editorial as ed, world_bible as wb, script_quality as qa
from truyen_ai.store import Store, StoryError, digest, json_text
from truyen_ai.studio_script_quality import ScriptAuditor
from truyen_ai.workflow import ChapterRun
from test_workflow import LocalAgentFixture


def outline():
    return dict(arc="Mây chờ đợi.", voices=[], decisions=[], sections=[
        dict(segment_id="d001", transition="Mở", beats=[dict(purpose="Chờ", picture="Bến sông", rhythm="Chậm")])])


def edit(**fields):
    return dict(dict(summary="Đủ", visual_review="Thấy bến", edits=[], holds=[], reported=[]), **fields)


def cut(line=1, field="text", before="Tôi chờ bên bờ.", after="Tôi đợi ở bến."):
    return dict(scene="s001", line=line, field=field, before=before, after=after, reason="Gọn hơn")


class EditorialTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        store = Store(Path(temp.name))
        store.add_story("mot", "Một")
        store.add_chapter("mot", 1, "Bến", "Mây chờ bên bờ.")
        self.chapter = ChapterRun(store, "mot", 1, runner=LocalAgentFixture())
        self.chapter.read_source()
        self.agent = Mock(instructions="")
        self.responses = [outline(), edit()]
        def request(role, unit, schema, prompt, label, check):
            result = self.responses.pop(0)
            check(result)
            return result
        self.agent.request.side_effect = request

    def test_outline_must_cover_real_source_in_order(self):
        for tag, quote in [("d002", "Mây"), ("d001", "Mưa")]:
            invalid = dict(outline(), decisions=[dict(segment_id=tag, handling="neutral", quote=quote,
                                                      direction="Giữ", reason="Chờ")])
            with self.assertRaises(StoryError):
                ed.validate_outline(invalid, {"d001": "Mây"})
        with self.assertRaises(StoryError):
            ed.validate_outline(outline(), {"d001": "Mây", "d002": "Mưa"})
        bad = dict(outline(), sections=[])
        self.responses.insert(0, bad)
        self.chapter.write_script(editor=self.agent)
        self.assertEqual(3, self.agent.request.call_count)

    def test_whole_chapter_once_metadata_bound_to_source_and_script(self):
        self.responses[-1]["edits"] = [cut()]
        script = self.chapter.write_script(editor=self.agent)
        self.assertEqual([c.args[0] for c in self.agent.request.call_args_list], ["editor-plan", "editor-cut"])
        revision = digest(json_text(script))
        notes = ed.read(self.chapter, revision)
        self.assertEqual(notes["after"]["comments"], 0)
        self.assertEqual(script["sections"][0]["scenes"][0]["lines"][0]["text"], "Tôi đợi ở bến.")
        self.assertIn("editorial", ScriptAuditor(self.chapter, Mock()).payload(script, 0))
        script["sections"][0]["scenes"][0]["title"] = "Đổi"
        self.chapter.save_script(script)
        self.assertIsNone(ed.read(self.chapter, digest(json_text(script))))
        (self.chapter.path / "source.txt").write_text("Mới", encoding="utf8")
        self.assertIsNone(ed.read(self.chapter, revision))

    def test_manual_preview_and_stale_edits_are_protected(self):
        draft = self.chapter.write_script()
        scene = draft["sections"][0]["scenes"][0]
        self.responses[-1]["edits"] = [cut()]
        manual = self.chapter.write_script(editor=self.agent, edits={"d001": dict(scenes=[scene], continuityChanged=True)})
        self.assertEqual(manual, draft)
        bad = [cut(before="Sai"), cut(line=99), cut(line=1, field="drop_comment", after=""), cut(after="")]
        result, notes = ed.apply_edit(self.chapter, draft, edit(edits=bad), {})
        self.assertEqual(result, draft)
        self.assertEqual(4, len(notes["skipped"]))

    def test_comment_deletion_remaps_line_but_never_deletes_last_line(self):
        draft = self.chapter.write_script()
        lines = draft["sections"][0]["scenes"][0]["lines"]
        lines.insert(0, dict(lines[0], text="Thừa", kind="binh"))
        report = dict(scene="s001", line=2, quote="chờ", reason="Có thể")
        result, notes = ed.apply_edit(self.chapter, draft, edit(
            edits=[cut(1, "drop_comment", "Thừa", "")], reported=[report]), {})
        self.assertEqual(1, notes["reported"][0]["line"])
        self.assertEqual(1, ed.metrics(result)["lines"])
        self.assertEqual(2, len(lines))
        with self.assertRaises(StoryError):
            ed.apply_edit(self.chapter, draft, edit(reported=[dict(report, quote="Sai")]), {})

    def test_unresolved_conflict_requires_a_person_but_not_for_a_mystery(self):
        self.responses[0]["decisions"].append(dict(segment_id="d001", quote="Mây chờ",
            handling="hold", direction="Xem nguồn", reason="Hai bản khác nhau"))
        script = self.chapter.write_script(editor=self.agent)
        reviewed = self.chapter.review()
        self.assertTrue(qa.blockers(reviewed, 10)[0]["manual_reason"])
        with self.assertRaises(StoryError):
            self.chapter.approve(impact_limit=10)
        auditor = ScriptAuditor(self.chapter, Mock())
        auditor.agent.job.id = "test"
        auditor.call = Mock(return_value=dict(issues=[], events=[], open_threads=["Còn bí mật"], revealed=[]))
        auditor.audit(script, 4, Mock())
        with self.assertRaises(StoryError):
            self.chapter.approve(impact_limit=4)
        self.assertEqual("manual", self.chapter.approve_manually(digest(json_text(script)))["approval_method"])
        self.assertFalse(ed.holds(dict(outline=outline(), holds=[]), "d001"))

    def test_reports_cannot_turn_into_explicit_events_or_change_scene_numbers(self):
        self.responses[-1]["reported"] = [dict(scene="s001", line=1, quote="chờ", reason="Chỉ là lời kể")]
        script = self.chapter.write_script(editor=self.agent)
        self.chapter.approve_manually(digest(json_text(script)))
        rows = wb.document(self.chapter)[1]
        self.assertEqual(["s001-reported"], list(rows))
        agent = Mock()
        agent.request.return_value = dict(facts=[dict(subject="Mây", detail="Mây chờ.", kind="event",
            source="s001-reported", known_by=[], period="nay", status="explicit")])
        wb.build(self.chapter, agent)
        fact = wb.retrieve(self.chapter, current=True, position=1)[0]
        self.assertEqual(("reported", "s001"), (fact["status"], fact["source"]))
        self.assertEqual([], wb.retrieve(self.chapter, current=True, position=0))

    def test_same_name_is_not_proof_two_people_are_one(self):
        scene = self.chapter.write_script()["sections"][0]["scenes"][0]
        scene["lines"][0].update(speaker="Chi", listener="Cô")
        voices = [dict(name="Châu Chi", aliases=["Chi", "Cô"]), dict(name="Lan", aliases=["Cô"])]
        raw = deepcopy(scene["lines"][0])
        ed.names([scene], dict(voices=voices))
        self.assertEqual(scene["lines"][0], dict(raw, speaker="Châu Chi"))

    def test_thoughts_and_comments_are_not_canonical(self):
        script = self.chapter.write_script()
        scene = script["sections"][0]["scenes"][0]
        scene.update(narrative_mode="suy-nghi")
        scene["lines"].append(dict(scene["lines"][0], kind="binh", text="Lời bình"))
        self.chapter.save_script(script)
        self.chapter.approve_manually(digest(json_text(script)))
        rows = wb.document(self.chapter)[1]
        self.assertNotIn("Lời bình", str(rows))
        self.assertEqual("reported", rows["s001-reported"]["status"])

    def test_alignment_restores_missing_decision_evidence_without_unrelated_book_text(self):
        from unittest.mock import patch
        initial = [dict(line=i, text="Nước chảy ra biển") for i in range(4)]
        extra = dict(line=4, text="Bà đặt tên cho đứa trẻ là Hương Giang.")
        payload = dict(source="Đứa trẻ", source_comparison=initial)
        rule = dict(handling="normalize", direction="Đặt tên cho đứa trẻ là Hương Giang.", quote="đứa trẻ")
        with patch.object(ed.world_source, "parallel_passages", return_value=initial+[extra]) as lookup:
            ed.align_evidence(self.chapter, payload, [rule, rule])
            self.assertEqual(initial+[extra], payload["source_comparison"])
            lookup.assert_called_once_with(self.chapter, "Đứa trẻ", limit=24)
            ed.align_evidence(self.chapter, {"source":"Chương gốc"}, [rule])
            self.assertEqual(lookup.call_count, 1)

    def test_prior_change_survives_intervening_scene_but_not_as_an_invented_fact(self):
        scene = self.chapter.write_script()["sections"][0]["scenes"][0]
        scene["cast"][0]["props"] = "Mũ mới"
        middle = deepcopy(scene)
        middle.update(narrative_mode="hoi-tuong")
        middle["cast"][0]["props"] = "Mũ cũ"
        sections = [dict(segment_id=f"d{i:03d}", scenes=[s]) for i, s in enumerate([scene, middle], 1)]
        current = dict(segment_id="d003", scenes=[scene])
        context = ed.prior_visual(sections, ["Mây đội mũ.", "Nhớ năm xưa."], current)
        self.assertEqual(context["prior_visual"]["sources"], {"d001": "Mây đội mũ."})
        self.assertEqual(context["prior_visual"]["anchors"][0]["props"], "Mũ mới")
        payload = dict(**context, **current, source="Ngày sau", reading_notes={}, address_matrix_vi={}, continuity={})
        def verified(quote):
            finding = dict(scene=1, field="cast.1.props", message="Sai mũ", rule_id="SOURCE_FACT_MISMATCH",
                           evidence_source="RAW_SOURCE", evidence_quote=quote, fix_hint="Đổi")
            return qa.findings([finding], payload)[0]["evidence_verified"]
        self.assertTrue(verified("Mây đội mũ"))
        self.assertFalse(verified("Mũ mới"))
        self.assertFalse(verified("Nhớ năm xưa"))
        other = deepcopy(current)
        other["scenes"][0]["cast"][0]["name"] = "Mưa"
        self.assertEqual({}, ed.prior_visual(sections, ["A", "B"], other))

    def test_script_panel_shows_evidence_and_escapes_story_text(self):
        from importlib.util import find_spec
        from threading import Thread
        from types import SimpleNamespace
        from truyen_ai.studio import Studio
        from truyen_ai.web import StudioHTTP
        from test_studio import SampleCodex
        if not find_spec("playwright"):
            self.skipTest("Requires local browser")
        from playwright.sync_api import sync_playwright, expect
        self.responses[0]["decisions"] = [dict(segment_id="d001", quote="Mây chờ",
            handling="neutral", direction="Đợi ở bến", reason="Giữ sự kiện")]
        self.responses[1].update(summary="<b>Không phải mã</b>", edits=[cut()])
        self.chapter.write_script(editor=self.agent)
        studio = Studio(Store(Path(__file__).resolve().parents[1], self.chapter.store.data),
                        SimpleNamespace(timeout=10, codex="codex"), provider=SampleCodex())
        self.addCleanup(studio.jobs.shutdown)
        server = StudioHTTP(studio, 0)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            try:
                page = browser.new_page()
                page.set_default_timeout(9000)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                for path in ("account", "gemini/account"):
                    page.route("**/api/"+path, lambda route: route.fulfill(json={"state": "signed-out"}))
                page.goto(server.url, wait_until="domcontentloaded")
                loc = page.locator
                loc('[data-action="scope"][data-value="2"]').first.click()
                loc('[data-action="node"][data-value="write"]').first.click()
                loc('.editor-notes > summary').click()
                expect(loc('.editor-notes')).to_contain_text("<b>Không phải mã</b>")
                loc('[data-preview-part="editor-source"] summary').click()
                expect(loc('[data-preview-part="editor-source"] article')).to_contain_text("Đợi ở bến")
                loc('[data-preview-part="editor-cuts"] summary').click()
                expect(loc('[data-preview-part="editor-cuts"] article')).to_contain_text("Tôi đợi ở bến.")
                loc('[data-action="panel"][data-value="script"]').first.click()
                expect(loc('#script-editor .editor-notes')).to_be_visible()
                self.assertFalse(errors)
            finally:
                browser.close()

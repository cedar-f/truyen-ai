"""Regression coverage for per-call usage and versioned visual research."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Condition
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import json

from truyen_ai.design_library import recall_options, research, profiles, source_drafts
from truyen_ai.store import Store, character_key
from truyen_ai.studio_jobs import StudioJob
from truyen_ai.studio_usage import UsageLedger
from truyen_ai.work_control import WorkStopped


class V2Tests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.store = Store(self.root)
        self.story = "ben-song"
        self.store.add_story(self.story, "Bến sông")
        self.ledger = UsageLedger(self.store)

    def test_each_new_turn_and_account_keeps_its_own_token_count(self):
        job = StudioJob(self.story, 2, "flow", "2", "gemini", Condition(), self.ledger)
        node = {"id": "gemini", "mark": "hash", "title": "Khung truyện"}
        job.begin_step("2", node, "a")
        identity = {"id": "a", "label": "A đã che"}

        def turn(prompt, options, *, emit, **kwargs):
            for usage in ({"inputTokens": 40, "totalTokens": 40},
                          {"inputTokens": 90, "outputTokens": 10, "cachedInputTokens": 30, "totalTokens": 100}):
                emit(usage={"total": usage})
            return {"text": "ok", "model": "actual-model"}

        provider = SimpleNamespace(turn=turn, usage_account=lambda: identity)
        options = {"model": "configured-model", "effort": "medium"}
        job.codex_turn(provider, "Kiểm tra ảnh 1", options, totals={"totalTokens": 200})
        identity = {"id": "b", "label": "B đã che"}
        job.codex_turn(provider, "Kiểm tra ảnh 2", options, totals=job.snapshot_usage())
        job.cache_hit()
        job.finish_step("2", "gemini", "done")
        job.begin_step("2", node, "a")
        job.finish_step("2", "gemini", "cancelled")
        self.assertEqual(200, job.data["usage"]["totalTokens"])
        view = self.ledger.list({"story": self.story, "chapter": 2, "sort": "tokens"})
        self.assertEqual(2, view["summary"]["count"])
        self.assertEqual(1, view["rows"][0]["saved"])
        self.assertEqual([100, 100], [row["totalTokens"] for row in self.ledger.calls(view["rows"][0]["id"])])
        self.assertEqual(100, self.ledger.list({"account": "b", "model": "actual-model"})["summary"]["totalTokens"])

    def test_memories_match_an_approved_identity_and_keep_ambiguous_sources_for_review(self):
        key = character_key("Mây")
        scene = {"scene_id": "s001", "narrative_mode": "hoi-tuong", "location": "Bến cũ",
                 "timeline": "mua-mua", "cast": [{"name": "Mây"}]}
        record = {"id": "1:s002", "location": "Bến cũ", "timeline": "mua-mua", "cast": [key], "words": "ben cu mua mua"}
        run = SimpleNamespace(store=self.store)
        with patch("truyen_ai.design_library.earlier_frames", return_value=[record]):
            self.assertEqual("1:s002", recall_options(run, [scene])["s001"]["selected"])
        with patch("truyen_ai.design_library.earlier_frames", return_value=[record, {**record, "id": "1:s003"}]):
            choice = recall_options(run, [scene])["s001"]
            self.assertEqual("", choice["selected"])
            self.assertTrue(choice["needsReview"])

    def test_unverified_research_is_saved_for_review_and_reused_without_another_call(self):
        key = character_key("Mây")
        run = SimpleNamespace(store=self.store, story_id=self.story, story={"title": "Bến sông"}, number=2)
        record = {"id": key, "silhouette": "Dáng gọn.", "scale": "", "acting": "", "equipment": "", "costume": "",
                  "limits": "", "sources": [{"url": "https://example.com/profile", "title": "Nguồn", "fact": "Dáng gọn."}]}
        calls = []
        job = SimpleNamespace(log=lambda *a: None, progress=lambda *a, **k: None, checkpoint=lambda: None,
                              codex_turn=lambda *a, **k: calls.append(1) or {"text": json.dumps({"characters": [record]})})
        cast = {key: {"id": key, "name": "Mây", "scenes": []}}
        with patch("truyen_ai.design_library.chapter_cast", return_value=cast):
            for _ in range(2):
                with self.assertRaises(WorkStopped) as caught:
                    research(run, job, None, {}, 10)
                self.assertEqual("waiting", caught.exception.state)
        self.assertEqual([1], calls)
        self.assertFalse(profiles(run))
        self.assertEqual("Dáng gọn.", source_drafts(run)[key]["silhouette"])

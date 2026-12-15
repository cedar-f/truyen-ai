"""End-to-end sequence decisions and per-image locks with a local fake Studio."""
import json
import unittest
from unittest.mock import patch

import test_director_preview as preview
from truyen_ai import director_repair, range_direction, sequence_review
from truyen_ai.store import StoryError, read_json, write_json


class SequenceGateTests(unittest.TestCase):
    def setUp(self):
        self.fx = preview.DirectorPreviewTests()
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.run = self.fx.run
        self.provider = self.fx.provider
        self.tag = self.fx.finding["frame"]
        self.suspect = dict(self.fx.finding, cause="anatomy", evidence="Đổi nét mặt khi quay.")
        self.verify = []
        self.verdict = dict(index=1, verdict="consistent", reference=2, impact=2,
                            evidence="Góc nghiêng đúng mẫu.", fix="")
        original = self.provider.turn

        def respond(prompt, options, *, schema, **kwargs):
            if schema == sequence_review.VERIFY:
                self.verify.append((prompt, kwargs["images"]))
                return dict(text=json.dumps(dict(verdicts=[self.verdict])))
            return original(prompt, options, schema=schema, **kwargs)
        self.provider.turn = respond

    def current(self):
        p = self.run.plan()
        j = self.run.job(p, self.tag)
        return p, j, self.run.image_request(p, j)["revision"]

    def rerun_sequence(self):
        # A valid preview is normally reused without entering the image pipeline.
        (self.run.path / "studio" / "candidate.json").unlink()
        self.fx.wait()
        self.fx.assert_preview()

    def test_same_design_survives_sequence_suspicion_with_exact_sample_and_cache(self):
        self.provider.sequence = [[self.suspect, self.suspect]]
        self.fx.wait()
        view = self.fx.assert_preview()
        self.assertEqual(len(self.verify), 1)
        p, item, _ = self.current()
        expected = [item["file"], p["references"][item["references"][0]]["file"]]
        self.assertEqual(self.verify[0][1], [self.run.store.asset(f) for f in expected])
        self.assertIn("Góc nghiêng đúng mẫu.", view["sequenceReview"]["suggestions"][0]["reason"])
        self.assertEqual(len(self.provider.draws), 3)
        self.assertFalse(self.provider.calls)
        sequence_review.review_path(self.run, None).unlink()
        self.rerun_sequence()
        self.assertEqual(len(self.verify), 1)

    def test_only_strong_confirmed_mismatch_changes_a_frame(self):
        self.provider.sequence = [[dict(self.suspect, cause="casting")]]
        self.verdict.update(verdict="confirmed", impact=9, evidence="Nhầm nhân vật đã duyệt.", fix="Đúng mẫu.")
        self.provider.decisions = [preview.decision()]
        self.fx.wait()
        self.assertEqual(len(self.verify), 1)
        self.assertEqual(len(self.provider.calls), 1)
        self.assertEqual(len(self.provider.draws), 4)
        _, item, _ = self.current()
        finding, = item["directorHistory"][0]["findings"]
        self.assertTrue(finding["verifiedSample"])
        self.assertEqual(finding["evidence"], self.verdict["evidence"])

    def test_bad_reference_number_never_authorizes_redraw(self):
        self.provider.sequence = [[self.suspect]]
        self.verdict.update(verdict="confirmed", reference=1, impact=10, fix="Sửa")
        self.fx.wait()
        self.assertFalse(self.provider.calls)
        self.assertEqual(len(self.fx.assert_preview()["sequenceReview"]["suggestions"]), 1)

    def test_weak_or_advisory_never_escalates_even_when_review_threshold_is_low(self):
        self.provider.sequence = [[dict(self.fx.finding, impact=6), dict(self.suspect, severity="warning")]]
        self.fx.wait(impactLimit=1)
        self.assertEqual(len(self.fx.assert_preview()["sequenceReview"]["suggestions"]), 2)
        self.assertFalse(self.verify or self.provider.calls)
        self.assertEqual(len(self.provider.draws), 3)

    def test_lock_protects_pixels_and_preserves_render_revision(self):
        self.fx.wait()
        old, item, rev = self.current()
        self.run.set_director_lock(self.tag, rev, True)
        p, locked, locked_rev = self.current()
        self.assertNotEqual(rev, locked_rev)
        self.assertEqual(self.run.image_plan_hash(old), self.run.image_plan_hash(p))
        self.assertEqual(locked["director_lock"], item["file"])
        self.assertTrue(self.fx.assert_preview()["candidateRevision"])
        with self.assertRaises(StoryError):
            self.run.set_director_lock(self.tag, rev, False)
        with self.assertRaises(StoryError):
            self.fx.studio.start_image(self.run, self.tag, locked_rev)
        with self.assertRaises(StoryError):
            self.run.import_image(self.tag, self.run.store.asset(item["file"]), "fixture")
        with self.assertRaises(StoryError):
            range_direction.interval(self.run, p, self.tag, self.tag)
        with self.assertRaises(StoryError):
            director_repair.apply(self.run, self.run.image_plan_hash(p), self.tag,
                                  [self.fx.finding], preview.decision())
        self.run.set_director_lock(self.tag, locked_rev, False)
        self.assertEqual(self.current()[1], item)

    def test_locked_finding_allows_resume_and_unlock_reopens_original_report(self):
        self.provider.sequence = [[self.fx.finding]]
        self.provider.decisions = [dict(preview.decision(), mode="hold", frames=[])]
        waiting = self.fx.wait("waiting")
        self.run.set_director_lock(self.tag, self.current()[2], True)
        self.fx.wait(resumeJob=waiting["id"])
        view = self.fx.assert_preview()
        self.assertIn("khóa", view["sequenceReview"]["suggestions"][0]["reason"])
        self.assertEqual(len(self.provider.draws), 3)
        self.run.set_director_lock(self.tag, self.current()[2], False)
        self.assertEqual(sequence_review.report(self.run, self.run.plan())["issues"], [self.fx.finding])

    def test_locked_new_review_skips_verification_and_unlock_requires_a_fresh_decision(self):
        self.fx.wait()
        self.run.set_director_lock(self.tag, self.current()[2], True)
        path = sequence_review.review_path(self.run, None)
        path.unlink()
        for f in (path.parent / "cache").glob("sequence-*.json"):
            f.unlink()
        self.provider.sequence = [[self.suspect]]
        self.rerun_sequence()
        self.assertFalse(self.verify or self.provider.calls)
        self.assertEqual(read_json(path)["lockedFrames"], [self.tag])
        self.run.set_director_lock(self.tag, self.current()[2], False)
        self.assertFalse(sequence_review.report(self.run, self.run.plan()))

    def test_unscored_legacy_error_cannot_be_used_to_redraw(self):
        self.fx.wait()
        path = sequence_review.review_path(self.run, None)
        report = read_json(path)
        report.pop("suggestions")
        report["issues"] = [self.suspect]
        write_json(path, report)
        self.assertFalse(sequence_review.report(self.run, self.run.plan()))
        self.rerun_sequence()
        self.assertFalse(self.provider.calls)

    def test_no_sample_does_not_guess_identity(self):
        with patch.object(sequence_review, "approved_samples", return_value=[]):
            self.provider.sequence = [[self.suspect]]
            self.fx.wait()
        self.assertFalse(self.verify or self.provider.calls)
        self.assertIn("Không có mẫu", self.fx.assert_preview()["sequenceReview"]["suggestions"][0]["reason"])

    def test_low_action_score_alone_cannot_force_a_redraw(self):
        rows = [dict(id=self.tag, motion=dict(kind="combat"))]
        review = dict(scores=dict.fromkeys(sequence_review.WEIGHTS, 5), issues=[],
                      weakest=self.tag, evidence="Ít thay đổi cỡ cảnh.", fix="Đổi góc nhìn.")
        errors, notes, suspects = sequence_review.triage(sequence_review.assess(review, rows)["issues"], set())
        self.assertFalse(errors or suspects)
        self.assertEqual(notes[0]["frame"], self.tag)

    def test_clear_missing_character_does_not_require_identity_comparison(self):
        issue = dict(self.fx.finding, cause="presence", impact=10)
        errors, notes, suspects = sequence_review.triage([issue, issue], set())
        self.assertEqual(errors, [issue])
        self.assertFalse(notes or suspects)

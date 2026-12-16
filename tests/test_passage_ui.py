"""Run the range controls in a disposable Studio. No external requests."""
from importlib.util import find_spec
from threading import Thread
import unittest

import test_director_preview as preview
from truyen_ai.web import StudioHTTP


@unittest.skipUnless(find_spec("playwright"), "Requires local browser")
class PassageUI(unittest.TestCase):
    def test_scene_options_and_range_preview(self):
        from playwright.sync_api import sync_playwright
        fixture = preview.DirectorPreviewTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.wait()
        server = StudioHTTP(fixture.studio, 0)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            try:
                page = browser.new_page()
                page.set_default_timeout(10000)
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                for path in ("account", "gemini/account"):
                    page.route("**/api/" + path, lambda route: route.fulfill(json={"state":"signed-out"}))
                page.goto(server.url, wait_until="domcontentloaded")
                page.locator('[data-action="scope"][data-value="3"]').first.click()
                page.locator('[data-action="flow3-tab"][data-value="assets"]').click()
                page.get_by_text("Thiết kế và căn cứ · 1 khung",exact=True).first.click()
                page.get_by_role("button",name="Hồ sơ địa danh",exact=True).click()
                page.locator(".wb-locations > summary").click()
                page.locator(".wb-locations .wb-row summary").first.click()
                page.locator(".wb-locations .wb-actor > summary").first.click()
                self.assertIn("Trục chính",page.locator(".wb-locations .wb-actor").first.inner_text())
                form = page.locator('[data-form="wb-location"]').first
                form.locator("textarea").fill("Giữ cổng bến bằng đá đỏ.")
                with page.expect_response(lambda r:r.url.endswith("/api/world-bible")) as saved:
                    form.locator("button").click()
                self.assertTrue(saved.value.ok,saved.value.text())
                page.locator('.wb-locations:not([open])').wait_for()
                page.keyboard.press("Escape")
                page.locator('[data-action="flow3-tab"][data-value="storyboard"]').click()
                for label, locked in (("Khóa khung", True), ("Mở khóa khung", False)):
                    with page.expect_response(lambda r: r.url.endswith("/api/director-lock")) as saved:
                        page.get_by_role("button", name=label, exact=True).first.click()
                    self.assertTrue(saved.value.ok, saved.value.text())
                    job = fixture.run.job(fixture.run.plan(), "s001-b01")
                    self.assertEqual(locked, job.get("director_lock") == job["file"])
                page.get_by_role("button", name="Khóa khung", exact=True).first.wait_for()
                page.locator('.combat-summary [data-action="combat-settings"]').click()
                form = page.locator('[data-form="combat-settings"]')
                form.locator('[name="spectacle"]').select_option("epic")
                form.locator('[name="effects"]').select_option("high")
                form.locator('[name="guidance"]').fill("Phân biệt cảnh thật và hồi ức.")
                previous = fixture.run.image_plan_hash(fixture.run.plan())
                with page.expect_response(lambda r: r.url.endswith("/api/combat-settings")) as saved:
                    form.locator('button.primary').click()
                self.assertTrue(saved.value.ok, saved.value.text())
                self.assertEqual(saved.value.json()["effects"],"high")
                page.locator(".combat-summary").get_by_text("Hoành tráng", exact=False).wait_for()
                self.assertEqual(previous, fixture.run.image_plan_hash(fixture.run.plan()))
                page.locator(".stage-notes summary").first.click()
                self.assertIn("Môi trường", page.locator(".stage-notes").first.inner_text())
                page.locator(".spatial-notes summary").first.click()
                self.assertIn("Trục cố định", page.locator(".spatial-notes").first.inner_text())
                page.locator(".occasion-notes summary").first.click()
                self.assertIn("Lên đường", page.locator(".occasion-notes").first.inner_text())
                self.assertIn("Mây", page.locator(".occasion-notes").first.inner_text())
                page.locator('[data-preview-part="direct-range"] summary').first.click()
                self.assertEqual(page.locator("#passage-first").input_value(), "s001-b01")
                self.assertEqual(page.locator("#passage-last").input_value(), "s001-b01")
                with page.expect_response(lambda r: r.url.endswith("/api/direct-range")) as reply:
                    page.locator('[data-action="direct-range"][data-value="new"]').click()
                self.assertTrue(reply.value.ok,reply.value.text())
                job = fixture.fx.wait_job(reply.value.json())
                self.assertEqual(job["state"],"done",job["message"])
                self.assertFalse(errors)
            finally:
                browser.close()


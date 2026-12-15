"""Regression for selecting a large chapter while its view request is still running."""
from importlib.util import find_spec
from threading import Event, Thread
import unittest
from unittest.mock import patch

import test_studio
from truyen_ai.web import StudioHTTP


@unittest.skipUnless(find_spec("playwright"), "Optional browser test requires Playwright")
class ChapterNavigationTests(unittest.TestCase):
    def test_selection_loading_retry_and_stale_responses_in_both_flows(self):
        from playwright.sync_api import sync_playwright, Error
        fixture = test_studio.StudioTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        server = StudioHTTP(fixture.studio, 0)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        release = Event()
        view = fixture.studio.view

        def delayed(story, chapter, *args):
            if chapter == 1:
                release.wait(12)
            return view(story, chapter, *args)

        with patch.object(fixture.studio, "view", side_effect=delayed), sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(channel="msedge", headless=True)
            except Error as exc:
                self.skipTest(f"Edge is unavailable: {exc}")
            page = browser.new_page()
            page.set_default_timeout(5000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for path in ("account", "gemini/account"):
                page.route("**/api/" + path, lambda route: route.fulfill(json={"state": "signed-out"}))
            page.add_init_script("""localStorage.setItem("truyen-studio-selection",
                JSON.stringify({story:"ben-song", chapter:2, scope:"2"}))""")
            chapter1 = page.locator('#chapter-list [data-value="1"]')
            chapter2 = page.locator('#chapter-list [data-value="2"]')
            loading = page.locator(".chapter-loading")
            try:
                page.goto(server.url, wait_until="domcontentloaded")
                page.locator(".node").first.wait_for()
                for scope, selector in (("2", ".node"), ("3", ".flow3-tabs")):
                    if scope == "3":
                        page.locator('[data-action="scope"][data-value="3"]').first.click()
                    content = page.locator(selector).first
                    content.wait_for()
                    release.clear()
                    chapter1.click()
                    loading.wait_for()
                    self.assertEqual(chapter1.get_attribute("aria-current"), "page")
                    self.assertIn("Chương 01", page.locator(".page-subtitle").inner_text())
                    self.assertFalse(content.is_visible())
                    chapter2.click()
                    content.wait_for()
                    release.set()
                    self.assertEqual(chapter2.get_attribute("aria-current"), "page")
                    page.route("**/api/view?*chapter=1&*",
                               lambda route: route.fulfill(status=409, json={"error": "Đang bận"}), times=1)
                    chapter1.click()
                    page.locator('[data-action="retry-chapter"]').click()
                    content.wait_for()
                    self.assertEqual(chapter1.get_attribute("aria-current"), "page")
                    self.assertEqual(page.locator(".scope-bar .selected").get_attribute("data-value"), scope)
                    chapter2.click()
                    content.wait_for()
                self.assertFalse(errors)
            finally:
                release.set()
                browser.close()

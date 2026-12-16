"""Navigate a disposable Flow 3 without submitting generation or review requests."""
from importlib.util import find_spec
from threading import Thread
import unittest

import test_director_preview as preview
from truyen_ai.web import StudioHTTP


@unittest.skipUnless(find_spec("playwright"), "Requires local browser")
class ReaderUI(unittest.TestCase):
    def test_reader_and_image_steps(self):
        from playwright.sync_api import sync_playwright
        fx = preview.DirectorPreviewTests()
        fx.setUp()
        self.addCleanup(fx.doCleanups)
        fx.provider.sequence = [[dict(fx.finding, cause="coverage")]]
        fx.provider.decisions = [dict(preview.decision(), mode="split", split_after=4,
                                      frames=[preview.shot(), preview.shot("Cận")])]
        fx.wait()
        view = fx.assert_preview()
        first, second = view["storyboard"]
        shots = {i["id"]: i for i in view["images"] if i["kind"] == "shot"}
        # The order of the image jobs is not the video order.
        view["images"].reverse()
        for kind in ("reference", "background"):
            image = next(i for i in view["images"] if i["kind"] == kind)
            view["images"].append(dict(image, id=kind+"-extra", view=kind=="background"))
        server = StudioHTTP(fx.studio, 0)
        Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            try:
                page = browser.new_page()
                page.set_default_timeout(7500)
                errors, writes = [], []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("request", lambda req: writes.append(req.url) if req.method != "GET" else None)
                for path in ("account", "gemini/account"):
                    page.route("**/api/" + path, lambda route: route.fulfill(json={"state":"signed-out"}))
                page.route("**/api/view?*", lambda route: route.fulfill(json=view))
                page.goto(server.url, wait_until="domcontentloaded")
                loc = page.locator
                loc('[data-action="scope"][data-value="3"]').first.click()

                def tab(key):
                    loc('.flow3-tabs [data-value="'+key+'"]').click()

                def check_frame(row):
                    self.assertEqual(loc("#reader-choice").input_value(), row["scene_id"])
                    self.assertEqual(loc(".reader-page figcaption").inner_text(), row["narration"])
                    self.assertEqual(loc(".reader-page img").get_attribute("src"), shots[row["scene_id"]]["image"])

                tab("reader")
                check_frame(first)
                self.assertTrue(loc(".pager-prev").is_disabled())
                loc(".pager-next").click()
                check_frame(second)
                self.assertTrue(loc(".pager-next").is_disabled())
                page.keyboard.press("ArrowLeft")
                check_frame(first)
                loc("#reader-choice").select_option(second["scene_id"])
                check_frame(second)
                tab("frames")
                loc(".pager-next").click()
                self.assertEqual(loc(".flow3-scenes .selected").get_attribute("data-value"), second["scene_id"])
                loc(".pager-prev").click()
                loc('[data-action="reader-start"]').click()
                check_frame(first)
                tab("assets")
                loc('[data-action="asset-browse"]').click()
                loc(".asset-viewer .pager-next").click()
                self.assertTrue(loc(".asset-viewer .pager-prev").is_enabled())
                page.keyboard.press("Escape")
                tab("work")
                for action in ("create-characters", "approve-characters", "create-sets", "approve-sets",
                               "create-shots", "gemini"):
                    step = next(node["id"] for node in view["steps"]["2"] if node["action"] == action)
                    loc('[data-action="node"][data-value="'+step+'"]').click()
                    loc("#image-choice").select_option(index=0)
                    ids = loc("#image-choice option").evaluate_all("items=>items.map(i=>i.value)")
                    loc("#image-workbench .pager-next").click()
                    self.assertEqual(loc("#image-choice").input_value(), ids[1])
                    self.assertTrue(loc(".image-job-preview img").evaluate(
                        "img => img.getBoundingClientRect().top >= "
                        "document.querySelector('#image-workbench .image-pager').getBoundingClientRect().bottom"))
                    loc("#image-workbench .pager-prev").click()
                    self.assertEqual(loc("#image-choice").input_value(), ids[0])
                loc(".reader-node").click()
                check_frame(first)
                self.assertFalse(loc(".chapter-reader [data-action^=approve]").count())
                shots[first["scene_id"]]["image"] = ""
                page.set_viewport_size({"width": 390, "height": 844})
                page.reload(wait_until="domcontentloaded")
                loc('.director-rail .reader-link').click()
                self.assertTrue(loc(".reader-missing").is_visible())
                self.assertEqual(loc(".reader-page figcaption").inner_text(), first["narration"])
                self.assertFalse(page.evaluate("document.documentElement.scrollWidth > innerWidth"))
                page.keyboard.press("ArrowRight")
                check_frame(second)
                self.assertFalse(writes)
                self.assertFalse(errors)
            finally:
                browser.close()

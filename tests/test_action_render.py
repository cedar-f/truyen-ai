from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageChops
from truyen_ai import comic, media


class ActionRender(unittest.TestCase):
    def test_real_voice_limits_fast_cuts_without_moving_the_end_of_the_line(self):
        first = 0
        length = int(media.RATE * 3.6)
        line = dict(start=0, pause_ms=400)
        self.assertEqual(media.action_cut(first, 35, 0, length, line, 0, 2), 48)
        self.assertEqual(media.action_cut(first, 67, 0, length, line, 0, 2), 48)
        # If even the full line plus its pause is short, share the available time.
        self.assertEqual(media.action_cut(0, 15, 0, 2*media.RATE, dict(start=0, pause_ms=0), 0, 2), 24)

    def test_pair_and_splash(self):
        with TemporaryDirectory() as directory:
            for layout in ("diagonal", "split"):
                scenes = [dict(scene_id=str(i), timeline="nay", location="Hồ", motion=dict(presentation=kind))
                          for i, kind in enumerate((layout, layout, "splash", "full", "rapid"))]
                pages = comic.page_groups(dict(scenes=scenes, jobs=[dict(kind="shot", id=s["scene_id"], group="g")
                                                                    for s in scenes]))
                self.assertEqual(list(map(len,pages)), [2,1,1,1])
                files = {}
                for i, color in enumerate(("red", "blue")):
                    files[str(i)] = Path(directory)/f"{i}.png"
                    Image.new("RGB", (320,180), color).save(files[str(i)])
                first, box = comic._comic_base(pages[0], files, "0", (640,360), 0)
                second, _ = comic._comic_base(pages[0], files, "1", (640,360), 0)
                self.assertNotEqual(ImageChops.difference(first,second).getbbox(), None)
                self.assertEqual(first.getpixel((320,80)), (255,0,0))
                self.assertEqual(second.getpixel((320,280)), (0,0,255))
                self.assertLess(box[-1], 230)

    def test_ffmpeg_motion_and_fallback(self):
        with TemporaryDirectory() as directory:
            for phase in ("rush", "peak", "echo", "pause"):
                scene = dict(motion=dict(phase=phase))
                self.assertEqual(media.camera_effect(scene,640,360,24,"off"), "")
                vf = media.camera_effect(scene,640,360,24,"auto")
                self.assertEqual(bool(vf), phase != "pause")
                media.ffmpeg("-f","lavfi","-i","testsrc=size=640x360:rate=24:duration=1",
                             "-vf","setsar=1"+vf,"-frames:v","24","-pix_fmt","yuv420p","-c:v","libx264",
                             Path(directory)/(phase+".mp4"))
            self.assertNotEqual(media.render_output_id("p","a","v","720p","plain"),
                                media.render_output_id("p","a","v","720p","plain","off"))


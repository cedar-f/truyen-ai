import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from truyen_ai import action_direction, store, prompt_compiler


class SafePlan(unittest.TestCase):
    def test_windows_transient_reader_and_permanent_denial(self):
        error = PermissionError(13, "sharing")
        with patch.object(store.sys, "platform", "win32"), patch.object(store.time, "sleep"):
            with patch.object(Path, "read_text", side_effect=[error, '{"saved":true}']):
                self.assertTrue(store.read_json(Path("plan"))["saved"])
            with patch.object(Path, "read_text", side_effect=error) as read:
                with self.assertRaises(PermissionError):
                    store.read_json(Path("plan"))
                self.assertEqual(read.call_count, 8)
            with patch.object(Path, "read_text", return_value="{") as read:
                with self.assertRaises(json.JSONDecodeError):
                    store.read_json(Path("plan"))
                self.assertEqual(read.call_count, 1)

    def test_reset_only_first_subbeat(self):
        u = dict(seconds=9, text="Một cơn gió dữ cuốn trôi tất cả đất đá trên đường", kind="combat",
                 start=0, end=9, continuous=False, environment_reset=True, section="x", beat="one")
        rows = action_direction.pace([u])
        self.assertGreater(len(rows), 1)
        for index, row in enumerate(rows):
            frame = prompt_compiler.compile_frame(row, {"prompt":"x"}, "x")
            self.assertEqual(frame.cut, index == 0)
            self.assertGreaterEqual(row["seconds"], 2)
        self.assertAlmostEqual(sum(row["seconds"] for row in rows), 9, places=5)

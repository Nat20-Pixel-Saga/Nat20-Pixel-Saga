"""The second channel: its own files, and a sign-in for any other channel is refused."""
import importlib.util
import json
import os
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent


def load(channel):
    with mock.patch.dict(os.environ, {"YT_CHANNEL": channel}):
        spec = importlib.util.spec_from_file_location("yt_" + (channel or "main"), ROOT / "scripts" / "youtube_upload.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


class ScintillaChannel(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(load("").LEDGER, ROOT / "wiki" / "data" / "youtube.json")
        yt = load("scintilla")
        self.assertEqual(yt.CONFIG, ROOT / "scintilla" / "youtube.json")
        self.assertEqual(yt.LEDGER, ROOT / "scintilla" / "data" / "uploads.json")

    def test_guard(self):
        yt = load("scintilla")
        mine = json.dumps({"items": [{"id": "UC_ramen", "snippet": {"title": "Timeslip Ramen"}}]}).encode()
        with mock.patch.object(yt, "_request", return_value=(200, {}, mine)):
            for want, ok in ((None, False), ("UC_scintilla", False), ("UC_ramen", True)):
                with mock.patch.object(yt, "load_config", return_value={"channel_id": want}):
                    if ok:
                        yt.confirm_channel("t")
                    else:
                        with self.assertRaises(SystemExit):
                            yt.confirm_channel("t")

    def test_plan(self):
        plan = json.loads((ROOT / "scintilla" / "plan.json").read_text())
        self.assertEqual(len({x["id"] for x in plan}), len(plan))
        for x in plan:
            self.assertLessEqual(len(x["title"]), 100)
            self.assertTrue((ROOT / "scintilla" / "shorts" / (x["file"][len("scintilla-"):-4] + ".py")).exists())


if __name__ == "__main__":
    unittest.main()

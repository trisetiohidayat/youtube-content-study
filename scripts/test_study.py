"""Offline regression checks. Run python3 scripts/test_study.py."""

import json
import re
import tempfile
import unittest
import subprocess
import shutil
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import study
import visuals

URL = "https://youtu.be/9_YSbXYJOJ4"
KEY = "9_YSbXYJOJ4"
VTT = """WEBVTT

00:00:00.240 --> 00:00:02.470 align:start position:0%
 
The<c> team</c>

00:00:02.480 --> 00:00:04.309
The team
does A &amp; B

00:00:05.000 --> 00:00:06.000
Next
"""


class Tests(unittest.TestCase):
    def test_url(self):
        for path in ("watch?v=" + KEY + "&list=abc", "shorts/" + KEY, "embed/" + KEY):
            self.assertEqual(study.video_id("https://www.youtube.com/" + path), KEY)
        with self.assertRaises(ValueError):
            study.video_id("https://example.com/watch?v=" + KEY)

    def test_vtt(self):
        rows = list(study.cues(VTT))
        self.assertEqual(rows[0][0], 0.24)
        self.assertEqual([r[2] for r in rows], ["The team", "does A & B", "Next"])

    def test_focus(self):
        data = dict(rows=list(study.cues(VTT)), duration=6)
        args = SimpleNamespace(at="00:03", end="00:05", query=None)
        self.assertEqual(study.focus(data, args), data["rows"][1:2])
        args.query = "NEXT"
        self.assertEqual(study.focus(data, args), data["rows"][1:])

    def test_split(self):
        rows = [(i, i + 1, "日本語 " + str(i)) for i in range(300)]
        data = dict(rows=rows, chapters=[(i, "") for i in range(0, 300, 30)])
        chunks = list(study.parts(data, 512))
        self.assertTrue(all(len(x.encode()) <= 512 for x in chunks))
        clean = re.sub(r"\[\d+:\d+\]", "", " ".join(chunks))
        self.assertEqual(clean.split(), " ".join(x[2] for x in rows).split())
        self.assertEqual(len(list(study.samples(data))), 8)

    def test_cache(self):
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(study, "BASE", Path(d)),
            patch.object(
                subprocess, "check_output", side_effect=AssertionError("network")
            ),
        ):
            folder = Path(d) / "example"
            raw = folder / "raw"
            raw.mkdir(parents=True)
            (folder / ".id").write_text(KEY)
            (folder / "sumber.md").touch()
            (raw / (KEY + ".info.json")).write_text(
                json.dumps({"title": "Test", "duration": 10})
            )
            track = raw / (KEY + ".en.vtt")
            track.write_text(VTT)
            args = SimpleNamespace(mode="summary", refresh=False)
            self.assertEqual(len(study.source(KEY, URL, args)[1]["rows"]), 3)
            args.mode = "deep"
            with patch.object(study, "cues", side_effect=AssertionError("reparse")):
                self.assertEqual(len(study.source(KEY, URL, args)[1]["rows"]), 3)
            track.write_text("")
            self.assertFalse(study.source(KEY, URL, args)[1]["rows"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg unavailable")
    def test_visual(self):
        with tempfile.TemporaryDirectory() as d:
            clip = Path(d) / "clip.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=black:s=160x120:d=2",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=white:s=160x120:d=4",
                    "-filter_complex",
                    "[0:v][1:v]concat=n=2:v=1:a=0",
                    clip,
                ],
                check=True,
            )
            args = (Path(d), URL, clip, 0, 6, 2, False, True)
            dest = visuals.render(*args)
            self.assertEqual(len(list(dest.glob("*.jpg"))), 2)
            self.assertTrue((dest / "t_000002.000s.jpg").exists())
            with patch.object(visuals, "choose", side_effect=AssertionError("rescan")):
                self.assertEqual(dest, visuals.render(*args))


if __name__ == "__main__":
    unittest.main()

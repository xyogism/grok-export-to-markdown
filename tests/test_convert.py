import gzip
import json
import os
import subprocess
import sys
import tempfile
import unittest

def open_(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures")
sys.path.insert(0, ROOT)
from grok_export_md.cli import convert  # noqa: E402


class Convert(unittest.TestCase):
    def run_convert(self, name, **kw):
        out = tempfile.mkdtemp()
        stats = convert(os.path.join(FIX, name), out, **kw)
        return out, stats

    def test_one_file_per_conversation_and_index(self):
        out, stats = self.run_convert("backend.json")
        self.assertEqual(stats["conversations"], 3)
        self.assertEqual(sorted(stats["other_top_level_keys"]), ["projects", "user"])
        files = os.listdir(os.path.join(out, "conversations"))
        self.assertEqual(len(files), 3)
        idx = json.loads(open_(os.path.join(out, "index.json")))
        self.assertEqual(idx["count"], 3)
        dates = [c["date"] for c in idx["conversations"]]
        self.assertEqual(dates, sorted(dates))
        index_md = open_(os.path.join(out, "INDEX.md"))
        self.assertIn("How do I run my own Bitcoin node?", index_md)
        self.assertIn("⭐", index_md)

    def test_gz_input_matches_plain(self):
        a, _ = self.run_convert("backend.json")
        b, _ = self.run_convert("backend.json.gz")
        self.assertEqual(sorted(os.listdir(os.path.join(a, "conversations"))),
                         sorted(os.listdir(os.path.join(b, "conversations"))))

    def test_messages_and_mongo_date(self):
        out, _ = self.run_convert("backend.json")
        f = [x for x in os.listdir(os.path.join(out, "conversations")) if "bitcoin-node" in x][0]
        text = open_(os.path.join(out, "conversations", f))
        self.assertIn("## User — 2026-01-05 15:00 UTC", text)
        self.assertIn("## Grok (grok-test)", text)
        self.assertIn("How much disk space?", text)

    def test_branch_follows_leaf(self):
        out, _ = self.run_convert("backend.json")
        f = [x for x in os.listdir(os.path.join(out, "conversations")) if "branched" in x][0]
        text = open_(os.path.join(out, "conversations", f))
        self.assertIn("New answer on the kept branch.", text)
        self.assertNotIn("OLD REGENERATED ANSWER", text)
        self.assertIn("branched", text)

    def test_empty_and_untitled(self):
        out, _ = self.run_convert("backend.json")
        f = [x for x in os.listdir(os.path.join(out, "conversations")) if "untitled" in x][0]
        self.assertIn("no messages", open_(os.path.join(out, "conversations", f)))

    def test_timezone_and_labels(self):
        out, _ = self.run_convert("backend.json", tz="America/Chicago", human_label="Me")
        f = [x for x in os.listdir(os.path.join(out, "conversations")) if "bitcoin-node" in x][0]
        text = open_(os.path.join(out, "conversations", f))
        self.assertIn("## Me — 2026-01-05 09:00 CST", text)

    def test_cli(self):
        out = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, "-m", "grok_export_md", os.path.join(FIX, "backend.json.gz"),
                            "-o", out], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.path.exists(os.path.join(out, "INDEX.md")))


if __name__ == "__main__":
    unittest.main()

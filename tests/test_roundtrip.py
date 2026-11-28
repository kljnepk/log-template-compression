"""Preserve log bytes and verify that input prefixes respect event boundaries."""
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reproduction"))
from compare_archives import compare
from prepare_input import event_prefix, wrap_log
from replay import measure


class Roundtrip(unittest.TestCase):
    def test_wrapped_lines_preserve_endings_and_quotes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "example.log"
            text = 'host "α" accepted\r\nhost "β" pending'
            path.write_bytes(text.encode())
            wrapped = wrap_log(path)
            back = "".join(json.loads(row)["msg"] for row in wrapped.splitlines())
            self.assertEqual(back.encode(), path.read_bytes())
            results = measure(wrapped)
            controls = compare(wrapped)
            self.assertEqual(results["sha256"], controls["sha256"])
            self.assertLessEqual(results["auto_bytes"], min(results["plain_bytes"], results["template_bytes"]))

    def test_event_prefix_keeps_only_complete_lines(self):
        lines = [b'{"value":0}\n', b'{"value":1}\n']
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.gz"
            path.write_bytes(gzip.compress(b"".join(lines) + b'{"partial":'))
            self.assertEqual(event_prefix(path, len(lines[0])+1), lines[0])
            self.assertEqual(event_prefix(path, 1000), b"".join(lines))

    def test_example_uses_all_four_xz_paths(self):
        result = measure((ROOT / "examples/events.jsonl").read_bytes())
        self.assertTrue(all(result[name+"_bytes"] > 0 for name in ("xz", "plain", "template", "auto")))

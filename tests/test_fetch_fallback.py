import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from nearthesis import snapshot
from nearthesis.snapshot import DATA_DIR, Snapshot, fetch, latest_snapshot


class FailingSource:
    def __init__(self, name):
        self.name, self.provider, self.url, self.note = name, "test", "https://example.invalid", ""

    def fetch(self):
        raise RuntimeError("HTTP 403 from CI runner")


class FetchFallbackTest(unittest.TestCase):
    def test_failed_source_reuses_last_good_copy_marked_stale(self):
        base = latest_snapshot(DATA_DIR)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            shutil.copytree(base, tmp / base.name)
            names = [p.stem for p in base.glob("*.json") if p.stem != "manifest"]
            with mock.patch.object(snapshot, "SOURCES", [FailingSource(n) for n in names]):
                out = fetch(data_dir=tmp)
            self.assertNotEqual(out.name, base.name)
            man = json.loads((out / "manifest.json").read_text())
            for n in names:
                self.assertTrue((out / f"{n}.json").exists(), n)
                self.assertEqual(man["files"][n]["status"], "stale")
                self.assertEqual(man["files"][n]["stale_from"], base.name)
            Snapshot(out).data(names[0])  # readable


if __name__ == "__main__":
    unittest.main()

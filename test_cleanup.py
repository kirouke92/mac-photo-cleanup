import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cleanup


def sample(base):
    root = base / "exports"
    folder = root / "20300101" / "20300101-153000-abcdef12"
    folder.mkdir(parents=True)
    photo = folder / "sample.jpg"
    photo.write_bytes(b"demo")
    manifest = base / "job.json"
    job = dict(folder=str(folder), id="example", state="ready", done=1,
               files=[dict(name=photo.name, size=4, sha=hashlib.sha256(b"demo").hexdigest())])
    manifest.write_text(json.dumps(job, indent=2))
    return root, manifest, photo, job


class Verification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.manifest, self.photo, self.job = sample(Path(tmp.name).resolve())
        self.check = lambda: cleanup.run(self.root, self.manifest)

    def test_dry_run(self):
        with patch("cleanup.subprocess.run") as move:
            self.assertIn("dry run", self.check())
            move.assert_not_called()
        self.assertTrue(self.photo.exists())

    def test_same_size_change(self):
        self.photo.write_bytes(b"edit")
        self.assertRaises(ValueError, self.check)

    def test_incomplete_or_outside(self):
        for change in [dict(done=True), dict(state="pending"), dict(done=0),
                       dict(folder="/tmp/20300101-153000-abcdef12")]:
            self.manifest.write_text(json.dumps({**self.job, **change}))
            self.assertRaises(ValueError, self.check)

    def test_extra_item(self):
        (self.photo.parent / ".hidden").touch()
        self.assertRaises(ValueError, self.check)

    def test_links(self):
        other = self.root / "other"
        os.link(self.photo, other)
        self.assertRaises(ValueError, self.check)
        self.photo.unlink()
        self.photo.symlink_to(other)
        self.assertRaises(ValueError, self.check)

    def test_no_fallback(self):
        with patch("cleanup.sys.platform", "darwin"), patch.object(Path, "is_file", return_value=True), \
                patch("cleanup.subprocess.run", side_effect=OSError) as move:
            self.assertRaises(OSError, cleanup.run, self.root, self.manifest, True)
            move.assert_called_once_with(["/usr/bin/trash", str(self.photo.parent)],
                                         check=True, timeout=30)
        self.assertTrue(self.photo.exists())


if __name__ == "__main__":
    unittest.main()

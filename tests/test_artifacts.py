import io
import json
import os
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from scripts.restore_artifact import main


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"GITHUB_REPOSITORY": "test/private", "GITHUB_WORKSPACE": self.tmp.name,
                                          "ALLOW_EMPTY_STATE": "false", "BOOTSTRAP_RELEASE_TAG": ""})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def metadata(self, artifacts):
        return subprocess.CompletedProcess([], 0, stdout=json.dumps({"artifacts": artifacts}).encode())

    def archive(self, name="evidence.sqlite"):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr(name, b"test archive payload")
        return subprocess.CompletedProcess([], 0, stdout=buffer.getvalue())

    def test_missing_state_requires_explicit_bootstrap(self):
        with patch("subprocess.run", return_value=self.metadata([])):
            with self.assertRaisesRegex(RuntimeError, "No retained state"):
                main()
        self.assertFalse((Path(self.tmp.name) / "data").exists())

    def test_explicit_bootstrap(self):
        with patch.dict(os.environ, {"ALLOW_EMPTY_STATE": "true"}), patch("subprocess.run", return_value=self.metadata([])):
            main()
        self.assertTrue((Path(self.tmp.name) / "data").is_dir())

    def test_latest_nonexpired_archive_restored(self):
        artifacts = [{"id": 1, "expired": False, "created_at": "2026-12-17"},
                     {"id": 2, "expired": False, "created_at": "2026-12-18"},
                     {"id": 3, "expired": True, "created_at": "2026-12-19"}]
        with patch("subprocess.run", side_effect=[self.metadata(artifacts), self.archive()]) as mocked:
            main()
        self.assertIn("/2/zip", mocked.call_args_list[1].args[0][-1])
        self.assertTrue((Path(self.tmp.name) / "data" / "evidence.sqlite").exists())

    def test_zip_traversal_rejected(self):
        artifacts = [{"id": 1, "expired": False, "created_at": "2026-12-18"}]
        with patch("subprocess.run", side_effect=[self.metadata(artifacts), self.archive("../escaped")]):
            with self.assertRaisesRegex(ValueError, "Unsafe archive"):
                main()
        self.assertFalse((Path(self.tmp.name) / "escaped").exists())

    def test_api_failure_does_not_bootstrap(self):
        with patch.dict(os.environ, {"ALLOW_EMPTY_STATE": "true"}), patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "gh")):
            with self.assertRaises(subprocess.CalledProcessError):
                main()
        self.assertFalse((Path(self.tmp.name) / "data").exists())
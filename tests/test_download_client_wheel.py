"""Check pinned release selection and reject changed bytes before installation."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import download_client_wheel as download


class DownloadClientWheelTests(unittest.TestCase):
    def setUp(self):
        self.pin = json.loads(
            (Path(__file__).resolve().parents[1] / "confido-client-wheel.json").read_text()
        )
        self.payload = b"wheel fixture"
        self.asset = self.pin["github"]["assets"]["linux-x86_64-cp315"]
        self.asset["sha256"] = hashlib.sha256(self.payload).hexdigest()

    def test_pinned_release_url_and_provenance(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(download.platform, "system", return_value="Linux"),
            patch.object(download.platform, "machine", return_value="x86_64"),
            patch.object(download.platform, "python_implementation", return_value="CPython"),
            patch.object(download.sys, "version_info", major=3, minor=15),
            patch.object(download, "fetch", return_value=self.payload) as fetch,
        ):
            wheel, source = download.download_pinned(self.pin, Path(directory))
            self.assertEqual(wheel.read_bytes(), self.payload)
        fetch.assert_called_once_with(
            "https://github.com/genxnetwork/confido/releases/download/v0.2.1a1/"
            + self.asset["name"]
        )
        self.assertEqual(source["release_tag"], "v0.2.1a1")
        self.assertEqual(source["source_commit"], self.pin["github"]["source_commit"])

    def test_changed_release_bytes_are_rejected_before_writing(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(download, "release_asset", return_value=self.asset),
            patch.object(download, "fetch", return_value=b"changed wheel"),
        ):
            with self.assertRaisesRegex(ValueError, "SHA-256 differs from pin"):
                download.download_pinned(self.pin, Path(directory))
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_missing_release_does_not_fall_back(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(download, "release_asset", return_value=self.asset),
            patch.object(download, "fetch", side_effect=RuntimeError("unavailable")) as fetch,
        ):
            with self.assertRaisesRegex(RuntimeError, "unavailable"):
                download.download_pinned(self.pin, Path(directory))
            fetch.assert_called_once()
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_unsupported_platform_does_not_download(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(download.platform, "system", return_value="Unsupported"),
            patch.object(download, "fetch") as fetch,
        ):
            with self.assertRaisesRegex(ValueError, "No Confido client release wheel"):
                download.download_pinned(self.pin, Path(directory))
            fetch.assert_not_called()


if __name__ == "__main__":
    unittest.main()

"""Negative fixtures for an independent verification of a downloaded APK."""
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verify_production_artifact import (
    CHECKSUM_PATH,
    verify_android_tools,
    verify_artifact,
    verify_provenance,
)

COMMIT = "ab" * 20
CERT = "cd" * 32
BYTES = b"fixture-only, not a real APK"
DIGEST = hashlib.sha256(BYTES).hexdigest()
VERSION = "0.2.1"
CODE = 3
SIGNER = f"Signer #1 certificate SHA-256 digest: {CERT}"
BADGING = f"package: name='ai.tayar.adaptive' versionCode='{CODE}' versionName='{VERSION}' platformBuildVersionName='15'"


class ProductionArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name) / "artifact"
        self.root.mkdir()
        self.apk = self.root / "app-release.apk"
        self.apk.write_bytes(BYTES)
        self.info = self.root / "android-apk-build-info.txt"
        self.checksum = self.root / "android-apk-sha256.txt"
        self.fields = {
            "app_name": "Tayar.ai", "app_version": VERSION, "package_id": "ai.tayar.adaptive",
            "commit": COMMIT, "signing_persistent": "true", "sha256": DIGEST,
        }
        self.write_info()
        self.checksum.write_text(f"{DIGEST}  {CHECKSUM_PATH}\n")
        self.config = self.root.parent / "app.json"
        self.config.write_text(json.dumps({
            "expo": {"name": "Tayar.ai", "version": VERSION,
                     "android": {"package": "ai.tayar.adaptive", "versionCode": CODE}}
        }))

    def tearDown(self):
        self.temp.cleanup()

    def write_info(self):
        self.info.write_text("".join(f"{key}={value}\n" for key, value in self.fields.items()))

    def verify(self):
        return verify_provenance(self.root, COMMIT, VERSION)

    def fake_run(self, signer=SIGNER, badging=BADGING):
        return [subprocess.CompletedProcess([], 0, signer, ""),
                subprocess.CompletedProcess([], 0, badging, "")]

    def test_good_provenance(self):
        actual, _, sha, size = self.verify()
        self.assertEqual((actual, sha, size), (self.apk, DIGEST, len(BYTES)))

    def test_ephemeral_signing_rejected(self):
        self.fields["signing_persistent"] = "false"
        self.write_info()
        with self.assertRaisesRegex(ValueError, "persistently"):
            self.verify()

    def test_stale_candidate_rejected(self):
        with self.assertRaisesRegex(ValueError, "commit/version"):
            verify_provenance(self.root, "ef" * 20, VERSION)

    def test_version_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "commit/version"):
            verify_provenance(self.root, COMMIT, "1.0.0")

    def test_tampered_bytes_rejected(self):
        self.apk.write_bytes(b"tampered binary")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.verify()

    def test_checksum_manifest_mismatch_rejected(self):
        self.checksum.write_text(f"{'ee' * 32}  {CHECKSUM_PATH}\n")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.verify()

    def test_checksum_manifest_unexpected_path_rejected(self):
        self.checksum.write_text(f"{DIGEST}  ../../another.apk\n")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.verify()

    def test_duplicate_build_key_rejected(self):
        with self.info.open("a") as file:
            file.write("signing_persistent=false\n")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.verify()

    def test_missing_apk_rejected(self):
        self.apk.unlink()
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.verify()

    def test_duplicate_apk_rejected(self):
        other = self.root / "sub"
        other.mkdir()
        (other / self.apk.name).write_bytes(BYTES)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            self.verify()

    def test_symlink_rejected(self):
        target = self.root.parent / "external.apk"
        target.write_bytes(BYTES)
        self.apk.unlink()
        self.apk.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "Unsafe"):
            self.verify()

    def test_wrong_signer_rejected(self):
        with patch("verify_production_artifact.subprocess.run", side_effect=self.fake_run(
            signer=f"Signer #1 certificate SHA-256 digest: {'ef' * 32}"
        )), self.assertRaisesRegex(ValueError, "fingerprint mismatch"):
            verify_android_tools(self.apk, CERT, VERSION, CODE, "apksigner", "aapt")

    def test_wrong_package_rejected(self):
        with patch("verify_production_artifact.subprocess.run", side_effect=self.fake_run(
            badging=BADGING.replace("ai.tayar.adaptive", "ai.other")
        )), self.assertRaisesRegex(ValueError, "package/versionCode/versionName"):
            verify_android_tools(self.apk, CERT, VERSION, CODE, "apksigner", "aapt")

    def test_wrong_version_code_rejected(self):
        with patch("verify_production_artifact.subprocess.run", side_effect=self.fake_run(
            badging=BADGING.replace("versionCode='3'", "versionCode='4'")
        )), self.assertRaisesRegex(ValueError, "package/versionCode/versionName"):
            verify_android_tools(self.apk, CERT, VERSION, CODE, "apksigner", "aapt")

    def test_native_signature_validation_failure(self):
        failure = subprocess.CalledProcessError(1, ["apksigner"])
        with patch("verify_production_artifact.subprocess.run", side_effect=failure):
            with self.assertRaises(subprocess.CalledProcessError):
                verify_android_tools(self.apk, CERT, VERSION, CODE, "apksigner", "aapt")

    def test_good_artifact_stages_exact_bytes_and_no_fake_acceptance(self):
        staged = self.root.parent / "staged.apk"
        report = self.root.parent / "evidence.json"
        with patch("verify_production_artifact.subprocess.run", side_effect=self.fake_run()):
            verify_artifact(self.root, self.config, COMMIT, CERT, "apksigner", "aapt", staged, report)
        self.assertEqual(staged.read_bytes(), BYTES)
        result = json.loads(report.read_text())
        self.assertEqual(result["apk_sha256"], DIGEST)
        self.assertEqual(result["artifact_verification"], "passed")
        self.assertEqual(result["device_acceptance"], "not_run")
        self.assertEqual(result["hosted_auth_acceptance"], "not_run")
        self.assertEqual(result["upgrade_acceptance"], "not_run")


if __name__ == "__main__":
    unittest.main()

"""Unit tests for the signed-upgrade evidence and package manager gate."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verify_production_upgrade import run, validate


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.new = root / "new.apk"
        self.old = root / "old.apk"
        self.new.write_bytes(b"new")
        self.old.write_bytes(b"old")
        self.ne = root / "new.json"
        self.oe = root / "old.json"
        self.n = self.info(self.new, 4, "ab" * 20)
        self.o = self.info(self.old, 3, "cd" * 20)
        self.n.update(device_acceptance="fresh_install_launch_relaunch_passed",
                      upgrade_acceptance="not_run",
                      device={"kind": "hosted_emulator", "api_level": 35, "abi": "x86_64"})
        self.save()

    def tearDown(self):
        self.temp.cleanup()

    def save(self):
        self.ne.write_text(json.dumps(self.n))
        self.oe.write_text(json.dumps(self.o))

    @staticmethod
    def info(apk, code, commit):
        return {"artifact_verification": "passed", "signing_persistent": True,
                "package_id": "ai.tayar.adaptive", "commit": commit,
                "certificate_sha256": "ef" * 32, "android_version_code": code,
                "apk_sha256": hashlib.sha256(apk.read_bytes()).hexdigest()}

    def test_valid(self):
        self.assertEqual(validate(self.new, self.ne, self.old, self.oe), (self.n, self.o))

    def test_equal_version_rejected(self):
        self.o["android_version_code"] = 4
        self.save()
        with self.assertRaisesRegex(ValueError, "increasing"):
            validate(self.new, self.ne, self.old, self.oe)

    def test_wrong_certificate_rejected(self):
        self.o["certificate_sha256"] = "de" * 32
        self.save()
        with self.assertRaisesRegex(ValueError, "signing"):
            validate(self.new, self.ne, self.old, self.oe)

    def test_tampered_prior_rejected(self):
        self.old.write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "Unverified"):
            validate(self.new, self.ne, self.old, self.oe)

    def test_unverified_fresh_install_rejected(self):
        self.n["device_acceptance"] = "not_run"
        self.save()
        with self.assertRaisesRegex(ValueError, "Fresh"):
            validate(self.new, self.ne, self.old, self.oe)

    @patch.dict("os.environ", {"GITHUB_ACTIONS": "true"})
    @patch("verify_production_upgrade.launch")
    @patch("verify_production_upgrade.installed_details")
    @patch("verify_production_upgrade.install")
    @patch("verify_production_upgrade.adb")
    def test_actual_upgrade_control_flow(self, adb, install, details, launch):
        adb.side_effect = ["1", "35", "x86_64", "", ""]
        details.side_effect = [(4, "fresh"), (3, "original"), (4, "original")]
        run(self.new, self.ne, self.old, self.oe)
        self.assertEqual([c.args for c in install.call_args_list],
                         [("uninstall", "ai.tayar.adaptive"), ("install", self.old),
                          ("install", "-r", self.new)])
        self.assertEqual(json.loads(self.ne.read_text())["upgrade_acceptance"],
                         "in_place_install_launch_relaunch_passed")


if __name__ == "__main__":
    unittest.main()

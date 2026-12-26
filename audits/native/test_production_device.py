"""Exercise the device gate's control flow with a fake adb, never a real handset."""
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("verify-production-install.sh").resolve()
FAKE_ADB = """#!/bin/bash
set -eu
case "$*" in
  "wait-for-device") ;;
  "shell getprop sys.boot_completed") echo 1 ;;
  "shell pm path android") echo package:/system/android.apk ;;
  "shell cmd package list packages") echo package:android ;;
  "shell getprop ro.build.version.sdk") echo 35 ;;
  "shell getprop ro.product.cpu.abi") echo x86_64 ;;
  "shell pm path ai.tayar.adaptive")
    if [[ -f "$MOCK_INSTALLED" ]]; then echo package:/data/app/ai.tayar.adaptive/base.apk; fi
    ;;
  "install "*)
    touch "$MOCK_INSTALLED"; echo Success ;;
  "shell monkey -p ai.tayar.adaptive 1") ;;
  "shell pidof ai.tayar.adaptive")
    if [[ "${MOCK_PROCESS_FAIL:-false}" == true ]]; then exit 1; else echo 123; fi ;;
  "shell am force-stop ai.tayar.adaptive") ;;
  *) echo "Unexpected adb request: $*" >&2; exit 3 ;;
esac
"""


class ProductionDeviceGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        bin_dir = root / "bin"
        bin_dir.mkdir()
        for name, code in [("adb", FAKE_ADB), ("sleep", "#!/bin/bash\nexit 0\n")]:
            f = bin_dir / name
            f.write_text(code)
            f.chmod(0o700)
        self.apk = root / "production.apk"
        self.apk.write_bytes(b"fixture")
        self.evidence = root / "evidence.json"
        self.evidence.write_text(json.dumps({
            "artifact_verification": "passed",
            "device_acceptance": "not_run",
            "hosted_auth_acceptance": "not_run",
            "upgrade_acceptance": "not_run",
            "signing_persistent": True,
            "package_id": "ai.tayar.adaptive",
            "apk_sha256": hashlib.sha256(self.apk.read_bytes()).hexdigest(),
        }))
        self.installed = root / "installed"
        self.env = os.environ.copy()
        for key in ("TEST_PHONE", "TEST_OTP", "MOCK_PROCESS_FAIL"):
            self.env.pop(key, None)
        self.env["PATH"] = str(bin_dir) + os.pathsep + self.env["PATH"]
        self.env["MOCK_INSTALLED"] = str(self.installed)

    def tearDown(self):
        self.temp.cleanup()

    def run_gate(self):
        return subprocess.run(
            ["bash", str(SCRIPT), str(self.apk), str(self.evidence)],
            env=self.env, capture_output=True, text=True, timeout=20,
        )

    def test_fresh_install_launch_marks_only_device_smoke_passed(self):
        process = self.run_gate()
        self.assertEqual(process.returncode, 0, process.stderr)
        report = json.loads(self.evidence.read_text())
        self.assertEqual(report["device_acceptance"], "fresh_install_launch_relaunch_passed")
        self.assertEqual(report["hosted_auth_acceptance"], "not_run")
        self.assertEqual(report["upgrade_acceptance"], "not_run")

    def test_tampered_binary_never_installed(self):
        self.apk.write_bytes(b"another binary")
        self.assertNotEqual(self.run_gate().returncode, 0)
        self.assertFalse(self.installed.exists())

    def test_existing_app_never_replaced(self):
        self.installed.touch()
        result = self.run_gate()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected an empty emulator", result.stderr)

    def test_process_failure_does_not_mark_acceptance(self):
        self.env["MOCK_PROCESS_FAIL"] = "true"
        self.assertNotEqual(self.run_gate().returncode, 0)
        self.assertEqual(json.loads(self.evidence.read_text())["device_acceptance"], "not_run")

    def test_rejects_auth_credentials(self):
        self.env["TEST_OTP"] = "test-only"
        self.assertNotEqual(self.run_gate().returncode, 0)
        self.assertFalse(self.installed.exists())


if __name__ == "__main__":
    unittest.main()

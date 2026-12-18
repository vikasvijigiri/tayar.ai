"""Exercise signing policy and evidence using controlled Android tool doubles.

No Android APK is signed by these tests; the hosted emulator workflow performs
actual signing/verification with the Android SDK.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("sign-qa-apk.sh")
QA_SECRETS = {
    "QA_ANDROID_KEYSTORE_BASE64": base64.b64encode(b"fixture keystore").decode(),
    "QA_ANDROID_KEYSTORE_PASSWORD": "fixture-store-secret",
    "QA_ANDROID_KEY_ALIAS": "fixture-key",
    "QA_ANDROID_KEY_PASSWORD": "fixture-key-secret",
}
KEYTOOL = '''#!/usr/bin/env python3
import os, sys
from pathlib import Path
assert os.environ["TAYAR_QA_STORE_PASS"]
assert os.environ["TAYAR_QA_KEY_PASS"]
assert "-storepass:env" in sys.argv
if "-exportcert" in sys.argv:
    Path(sys.argv[sys.argv.index("-file") + 1]).write_bytes(b"fixture certificate")
else:
    Path(sys.argv[sys.argv.index("-keystore") + 1]).write_bytes(b"fake ephemeral keystore")
'''
APKSIGNER = '''#!/usr/bin/env python3
import os, sys
from pathlib import Path
if sys.argv[1] == "sign":
    args = sys.argv
    assert Path(args[args.index("--ks") + 1]).is_file()
    assert args[args.index("--v1-signing-enabled") + 1] == "false"
    assert args[args.index("--v2-signing-enabled") + 1] == "true"
    assert args[args.index("--v3-signing-enabled") + 1] == "true"
    assert args[args.index("--ks-pass") + 1] == "env:TAYAR_QA_STORE_PASS"
    assert os.environ["TAYAR_QA_STORE_PASS"]
    assert not any(k.startswith("QA_ANDROID_KEY") for k in os.environ)
else:
    print("Verified using v1 scheme (JAR signing): false")
    v2 = "--max-sdk-version" in sys.argv
    print("Verified using v2 scheme (APK Signature Scheme v2): " + ("true" if v2 and not os.getenv("MOCK_NO_V2") else "false"))
    print("Verified using v3 scheme (APK Signature Scheme v3): true")
    print("Signer #1 certificate DN: " + ("CN=Android Debug" if os.getenv("MOCK_DEBUG") else "CN=QA Candidate"))
    mismatched = os.getenv("MOCK_MISMATCH") and "test.apk" in sys.argv[-1]
    label = "Signer certificate" if os.getenv("MOCK_UNNUMBERED") else "Signer #1 certificate"
    if os.getenv("MOCK_SCHEME_PREFIX"):
        label = ("V2" if v2 else "V3.0") + " Signer: certificate"
    import hashlib
    digest = hashlib.sha256(b"fixture certificate").hexdigest()
    print(label + " SHA-256 digest: " + ("b" * 64 if mismatched or os.getenv("MOCK_WRONG_KEY") else digest))
'''


class QaSignerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        bin_dir = self.root / "bin"
        sdk = self.root / "sdk"
        signer = sdk / "build-tools" / "36.0.0" / "apksigner"
        signer.parent.mkdir(parents=True)
        bin_dir.mkdir()
        for path, script in ((bin_dir / "keytool", KEYTOOL), (signer, APKSIGNER)):
            path.write_text(script)
            path.chmod(0o700)
        (self.root / "app.apk").write_bytes(b"mock application APK")
        (self.root / "test.apk").write_bytes(b"mock instrumentation APK")
        self.env = dict(os.environ)
        for key in (*QA_SECRETS, "REQUIRE_AUTHENTICATED_E2E", "AUTH_QA_CONFIG_VERIFIED", "GITHUB_ACTIONS"):
            self.env.pop(key, None)
        self.env["ANDROID_HOME"] = str(sdk)
        self.env["PATH"] = str(bin_dir) + os.pathsep + self.env["PATH"]

    def run_signer(self, **extra):
        result = subprocess.run(
            ["bash", str(SCRIPT), "app.apk", "test.apk"],
            cwd=self.root, env={**self.env, **extra}, capture_output=True, text=True,
        )
        for secret in QA_SECRETS.values():
            self.assertNotIn(secret, result.stdout + result.stderr)
        return result

    def test_ephemeral_pair_records_same_certificate(self):
        result = self.run_signer()
        self.assertEqual(result.returncode, 0, result.stderr)
        path = self.root / "qa-artifacts" / "qa-signing-provenance.json"
        evidence = json.loads(path.read_text())
        self.assertEqual(evidence["mode"], "ephemeral")
        self.assertEqual(evidence["certificate_sha256"], hashlib.sha256(b"fixture certificate").hexdigest())
        self.assertEqual(len(evidence["apks"]), 2)

    def test_smoke_rejects_any_persistent_qa_credential(self):
        result = self.run_signer(QA_ANDROID_KEY_ALIAS="fixture-key")
        self.assertNotEqual(result.returncode, 0)

    def test_auth_requires_verified_config_and_complete_key(self):
        result = self.run_signer(REQUIRE_AUTHENTICATED_E2E="true", **QA_SECRETS)
        self.assertNotEqual(result.returncode, 0)
        result = self.run_signer(REQUIRE_AUTHENTICATED_E2E="true", AUTH_QA_CONFIG_VERIFIED="true")
        self.assertNotEqual(result.returncode, 0)

    def test_auth_with_verified_config_and_key(self):
        result = self.run_signer(
            REQUIRE_AUTHENTICATED_E2E="true", AUTH_QA_CONFIG_VERIFIED="true", **QA_SECRETS
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = json.loads((self.root / "qa-artifacts/qa-signing-provenance.json").read_text())
        self.assertEqual(evidence["mode"], "dedicated_staging")

    def test_scheme_prefixed_signer_report(self):
        result = self.run_signer(MOCK_SCHEME_PREFIX="true")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unnumbered_signer_report(self):
        result = self.run_signer(MOCK_UNNUMBERED="true")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_independent_v2_fails(self):
        result = self.run_signer(MOCK_NO_V2="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse((self.root / "qa-artifacts/qa-signing-provenance.json").exists())

    def test_debug_or_different_certificates_fail(self):
        for flag in ("MOCK_DEBUG", "MOCK_MISMATCH", "MOCK_WRONG_KEY"):
            with self.subTest(flag=flag):
                result = self.run_signer(**{flag: "true"})
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((self.root / "qa-artifacts/qa-signing-provenance.json").exists())


if __name__ == "__main__":
    unittest.main()

"""Fast checks for the QA generator, isolation and OTP response contracts."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

SCRIPT = Path(__file__).with_name("prepare-device-emulator-qa.py")
spec = importlib.util.spec_from_file_location("device_qa", SCRIPT)
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)
REPO = SCRIPT.parents[2]


class VariantTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.source = self.base / "repo" / "mobile"
        self.source.mkdir(parents=True)
        self.target = self.base / "variant"
        (self.source / "src/auth").mkdir(parents=True)
        app = {
            "expo": {
                "name": "Tayar.ai", "scheme": "tayarai",
                "android": {"package": "ai.tayar.adaptive", "allowBackup": False},
                "plugins": [["expo-build-properties", {"android": {"usesCleartextTraffic": False}}]],
            }
        }
        (self.source / "app.json").write_text(json.dumps(app))
        (self.source / "App.tsx").write_text('const API_BASE_URL = "https://tayar-ai-api.onrender.com";\n')
        (self.source / "src/auth/firebase.ts").write_text(
            """import auth, { FirebaseAuthTypes } from "@react-native-firebase/auth";
import { GoogleSignin } from "@react-native-google-signin/google-signin";
import { resolveGoogleWebClientId } from "./googleClient";
export function configureFirebaseAuth(): void {
  GoogleSignin.configure({ webClientId: resolveGoogleWebClientId(auth().app.options, {}), offlineAccess: false });
}
export async function signInWithGoogle(): Promise<FirebaseAuthTypes.UserCredential> {
  return auth().signInWithCredential(null);
}
export async function reauthenticateGoogle(user: FirebaseAuthTypes.User): Promise<string> {
  return auth().currentUser.getIdToken();
}
export async function signOutFirebase(): Promise<void> {
  await auth().signOut();
  await GoogleSignin.signOut().catch(() => undefined);
}
export async function getToken(): Promise<string> {
  const user = auth().currentUser;
  return auth().currentUser.getIdToken();
}
"""
        )
        (self.source / "src/auth/googleClient.ts").write_text(
            'const PRODUCTION_CLIENT = "1019590571254-real.apps.googleusercontent.com";\n'
            'const PRODUCTION_PROJECT_NUMBER = "1019590571254";\n'
        )
        (self.source / "google-services.json").write_text('{"secret":"must-not-copy"}')
        (self.source / ".env.local").write_text('must-not-copy')
        (self.source / "release.keystore").write_text('must-not-copy')

    def test_variant_is_new_project_and_source_untouched(self):
        original = {p.relative_to(self.source): p.read_bytes() for p in self.source.rglob("*") if p.is_file()}
        qa.make_variant(self.source, self.target)
        self.assertEqual(original, {p.relative_to(self.source): p.read_bytes() for p in self.source.rglob("*") if p.is_file()})
        self.assertEqual(json.loads((self.target / "app.json").read_text())["expo"]["android"]["package"], qa.PACKAGE)
        self.assertEqual(json.loads((self.target / "google-services.json").read_text())["project_info"]["project_id"], qa.PROJECT)
        self.assertFalse((self.target / ".env.local").exists())
        self.assertFalse((self.target / "release.keystore").exists())
        self.assertIn(qa.API_URL, (self.target / "App.tsx").read_text())
        firebase = (self.target / "src/auth/firebase.ts").read_text()
        self.assertIn(qa.AUTH_URL, firebase)
        self.assertEqual(firebase.count("Google is disabled in device emulator QA"), 2)
        self.assertNotIn("GoogleSignin.configure", firebase)
        self.assertNotIn("GoogleSignin.signOut", firebase)
        self.assertNotIn("1019590571254", (self.target / "src/auth/googleClient.ts").read_text())

    def test_refuses_any_additional_network_destination(self):
        app = self.source / "App.tsx"
        app.write_text(app.read_text() + 'const extra = "https://tayar-ai-api.onrender.com.evil.example";\n')
        with self.assertRaises(ValueError):
            qa.make_variant(self.source, self.target)

    def test_refuses_production_tree_or_weakened_security(self):
        with self.assertRaises(ValueError):
            qa.make_variant(self.source, self.source.parent / "qa")
        app = json.loads((self.source / "app.json").read_text())
        app["expo"]["android"]["allowBackup"] = True
        (self.source / "app.json").write_text(json.dumps(app))
        with self.assertRaises(ValueError):
            qa.make_variant(self.source, self.target)

    def test_generated_manifest_uses_exact_emulator_host(self):
        qa.make_variant(self.source, self.target)
        manifest = self.target / "android/app/src/main/AndroidManifest.xml"
        manifest.parent.mkdir(parents=True)
        manifest.write_text('<manifest xmlns:android="http://schemas.android.com/apk/res/android"><application android:allowBackup="false" android:usesCleartextTraffic="false"/></manifest>')
        # The real Expo manifest element has attributes; ending /> is legal too.
        qa.configure_generated_manifest(self.target)
        app = ET.parse(manifest).getroot().find("application")
        self.assertEqual(app.get(qa.ANDROID + "usesCleartextTraffic"), "false")
        self.assertEqual(app.get(qa.ANDROID + "networkSecurityConfig"), "@xml/" + qa.RESOURCE)
        root = ET.parse(manifest.parent / f"res/xml/{qa.RESOURCE}.xml").getroot()
        self.assertEqual(len(root), 2)
        self.assertEqual(root[0].attrib, {"cleartextTrafficPermitted": "false"})
        self.assertEqual(root[1].attrib, {"cleartextTrafficPermitted": "true"})
        self.assertEqual(root[1][0].attrib, {"includeSubdomains": "false"})
        self.assertEqual(root[1][0].text, qa.HOST)
        with self.assertRaises(ValueError):
            qa.configure_generated_manifest(self.target)

    def test_packaged_manifest_binds_numeric_or_qualified_reference(self):
        template = ('<manifest package="ai.tayar.adaptive.qa" xmlns:android="http://schemas.android.com/apk/res/android">'
                    '<application android:allowBackup="false" android:usesCleartextTraffic="false" '
                    'android:networkSecurityConfig="REFERENCE"/></manifest>')
        resources = "    resource 0x7f140123 ai.tayar.adaptive.qa:xml/qa_device_network_security\n"
        for ref in ("@0x7f140123", "@ref/0x7f140123", "@ai.tayar.adaptive.qa:xml/qa_device_network_security", "@xml/qa_device_network_security"):
            qa.validate_packaged_manifest(template.replace("REFERENCE", ref), resources)
        for ref in ("@0x7f140124", "@xml/unsafe", ""):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                qa.validate_packaged_manifest(template.replace("REFERENCE", ref), resources)
        with self.assertRaises(ValueError):
            qa.validate_packaged_manifest(template.replace("REFERENCE", "@0x7f140123"), "")


    def test_packaged_network_path_resolves_shortened_resource_not_neighbor(self):
        apk = self.base / "app.apk"
        with zipfile.ZipFile(apk, "w") as archive:
            archive.writestr("res/aB.xml", b"binary XML")
            archive.writestr("res/other.xml", b"another XML")
        table = ("    resource 0x7f140123 ai.tayar.adaptive.qa:xml/qa_device_network_security\n"
                 "      () (file) res/aB.xml type=XML\n"
                 "    resource 0x7f140124 xml/unrelated\n"
                 "      () (file) res/other.xml type=XML\n")
        self.assertEqual(qa.packaged_network_resource_path(table, apk), "res/aB.xml")
        for bad in (
            table.replace("res/aB.xml", "res/missing.xml"),
            table.replace("res/aB.xml", "res/../other.xml"),
            table.replace("() (file) res/aB.xml type=XML", "() (file) res/aB.xml type=XML\n      (v23) (file) res/other.xml type=XML"),
            table.replace("() (file) res/aB.xml type=XML", "() @0x7f140124"),
            table.replace("qa_device_network_security", "wrong_policy"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qa.packaged_network_resource_path(bad, apk)


    def test_packaged_network_domain_requires_aapt2_text_under_exact_element(self):
        # apkanalyzer may emit a self-closing domain even when binary XML has text.
        decoded = qa.NETWORK_XML.replace(">10.0.2.2</domain>", "/>")
        tree = (
            "E: network-security-config (line=2)\n"
            "    E: base-config (line=3)\n"
            "      A: cleartextTrafficPermitted=false\n"
            "    E: domain-config (line=4)\n"
            "      A: cleartextTrafficPermitted=true\n"
            "        E: domain (line=5)\n"
            "          A: includeSubdomains=false\n"
            "            T: '10.0.2.2'\n"
        )
        qa.validate_packaged_network_xml(decoded, tree)
        qa.validate_packaged_network_xml(qa.NETWORK_XML, tree)
        for bad in (
            tree.replace("10.0.2.2", "10.0.2.20"),
            tree.replace("            T:", "        T:"),
            tree.replace("            T: '10.0.2.2'\n", ""),
            tree + "            T: 'example.invalid'\n",
            tree + "        E: domain (line=7)\n",
            tree.replace("E: domain (", "E: other ("),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qa.validate_packaged_network_xml(decoded, bad)
        for bad in (
            qa.NETWORK_XML.replace("10.0.2.2", "example.invalid"),
            qa.NETWORK_XML.replace('includeSubdomains="false"', 'includeSubdomains="true"'),
            qa.NETWORK_XML.replace('cleartextTrafficPermitted="false"', 'cleartextTrafficPermitted="true"'),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                qa.validate_packaged_network_xml(bad, tree)

    def test_split_keeps_continuation_and_signout_without_launch_reset(self):
        flow = self.base / "journey.yaml"
        flow.write_text('appId: ai.tayar.adaptive\n---\n- launchApp:\n    clearState: true\n- inputText: "${TEST_PHONE}"\n- scrollUntilVisible:\n    element:\n      id: "auth-otp"\n- tapOn:\n    id: "auth-otp"\n- inputText: "${TEST_OTP}"\n- tapOn: "Sign out securely"\n')
        out = self.base / "flows"
        qa.split_flow(flow, out)
        request = (out / "request-otp.yaml").read_text()
        journey = (out / "verify-and-navigate.yaml").read_text()
        self.assertIn("clearState: true", request)
        self.assertNotIn("TEST_OTP", request)
        self.assertIn("TEST_OTP", journey)
        self.assertNotIn("launchApp", journey)
        self.assertIn("Sign out securely", journey)
        self.assertTrue(request.startswith(f"appId: {qa.PACKAGE}"))
        self.assertTrue(journey.startswith(f"appId: {qa.PACKAGE}"))

    def test_split_allows_only_data_preserving_process_restart(self):
        flow = self.base / "journey.yaml"
        prefix = ('appId: ai.tayar.adaptive\n---\n- launchApp:\n    clearState: true\n'
                  '- inputText: "${TEST_PHONE}"\n- tapOn:\n    id: "auth-otp"\n- inputText: "${TEST_OTP}"\n')
        restart = "- launchApp:\n    clearState: false\n    stopApp: true\n"
        flow.write_text(prefix + restart)
        out = self.base / "restart"
        qa.split_flow(flow, out)
        self.assertIn(restart, (out / "verify-and-navigate.yaml").read_text())
        for bad in ("- launchApp:\n    clearState: true\n", "- launchApp: other.app\n", "- clearState\n"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                flow.write_text(prefix + bad)
                qa.split_flow(flow, self.base / "invalid")

    def test_otp_rejects_ambiguous_or_foreign_phone(self):
        known = {"phoneNumber": "+916000000000", "sessionInfo": "test-session", "code": "012345"}
        self.assertEqual(qa.get_otp({"verificationCodes": [known]}), "012345")
        for entries in ([], [known, known], [{**known, "phoneNumber": "+916000000001"}], [{**known, "code": "invalid"}]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                qa.get_otp({"verificationCodes": entries})


class JourneyDiagnosticTests(unittest.TestCase):
    def test_only_known_milestones_leave_the_runner(self):
        result = qa.diagnose_journey(
            'Input 123456 COMPLETED\nAssert Your learning dashboard COMPLETED\n'
            'Tap on ^Learn$ COMPLETED\nAssert Choose your exam FAILED private token 987654'
        )
        self.assertEqual(result, {
            "last_reported_completed": "learn_navigation",
            "reported_failure": "exam_catalog",
        })
        self.assertNotIn("987654", json.dumps(result))

    def test_restart_title_button_and_cancellation_are_distinct(self):
        for selector, expected in (
            ("practice-restart-footer", "restart_trigger"),
            ("^Start a new set[?]$", "restart_title"),
            ("^Start new set$", "restart_confirm_button"),
            ("^Cancel$", "restart_cancel"),
        ):
            with self.subTest(selector=selector):
                result = qa.diagnose_journey(f"Tap {selector} FAILED sensitive payload")
                self.assertEqual(result["reported_failure"], expected)
                self.assertNotIn("sensitive payload", json.dumps(result))

    def test_unknown_and_ambiguous_lines_do_not_leak(self):
        result = qa.diagnose_journey(
            'FAILED user@example.com 123456\nYour Progress My Profile FAILED'
        )
        self.assertEqual(result, {
            "last_reported_completed": "unknown", "reported_failure": "unknown",
        })


class BackendIsolationTests(unittest.TestCase):
    def test_backend_fails_closed_on_external_config_and_credentials(self):
        script = REPO / "backend/scripts/qa_device_emulator_backend.py"
        spec = importlib.util.spec_from_file_location("qa_backend", script)
        backend = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(backend)
        backend.require_isolation(dict(backend.ENVIRONMENT))
        backend.require_isolation({**backend.ENVIRONMENT, "FIREBASE_CONFIG": '{"projectId":"demo-tayar-device"}'})
        for alteration in (
            {"FIREBASE_AUTH_EMULATOR_HOST": "example.com:9099"},
            {"FIRESTORE_EMULATOR_HOST": "example.com:8080"},
            {"FIREBASE_PROJECT_ID": "production"},
            {"FIREBASE_SERVICE_ACCOUNT_JSON": "forbidden"},
            {"FIREBASE_CONFIG": '{"projectId":"production"}'},
            {"FIREBASE_CONFIG": "config.json"},
            {"FIREBASE_CONFIG": "[]"},
            {"GOOGLE_CLOUD_PROJECT": "production"},
            {"GOOGLE_APPLICATION_CREDENTIALS": "/forbidden"},
            {"GROQ_API_KEY": "forbidden"},
            {"APP_ENVIRONMENT": "production"},
        ):
            with self.subTest(alteration=alteration), self.assertRaises(RuntimeError):
                backend.require_isolation({**backend.ENVIRONMENT, **alteration})


if __name__ == "__main__":
    unittest.main()

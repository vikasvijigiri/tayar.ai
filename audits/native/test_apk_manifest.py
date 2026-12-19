import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("verify_apk_manifest", Path(__file__).with_name("verify-apk-manifest.py"))
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


def manifest(extra="", app='android:allowBackup="false" android:usesCleartextTraffic="false"', package=policy.PACKAGE):
    return f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{package}">
      <uses-permission android:name="android.permission.INTERNET"/>{extra}<application {app}/>
    </manifest>'''


class ManifestPolicyTests(unittest.TestCase):
    def test_accepts_minimal_safe_manifest(self):
        self.assertEqual(policy.verify(manifest())["status"], "passed")

    def test_denies_forbidden_permissions_even_sdk_conditioned(self):
        for name in policy.FORBIDDEN:
            for tag in ("uses-permission", "uses-permission-sdk-23"):
                with self.subTest(name=name, tag=tag), self.assertRaisesRegex(ValueError, "Forbidden"):
                    policy.verify(manifest(f'<{tag} android:name="{name}"/>'))

    def test_missing_required_permission_fails(self):
        with self.assertRaisesRegex(ValueError, "required permission"):
            policy.verify(manifest().replace("android.permission.INTERNET", "android.permission.VIBRATE"))

    def test_wrong_package_and_duplicate_application_fail(self):
        with self.assertRaisesRegex(ValueError, "Unexpected APK"):
            policy.verify(manifest(package="other.app"))
        with self.assertRaisesRegex(ValueError, "Expected one"):
            policy.verify(manifest().replace("</manifest>", "<application/></manifest>"))

    def test_missing_or_unsafe_app_settings_fail_closed(self):
        for app in ('', 'android:allowBackup="true" android:usesCleartextTraffic="false"',
                    'android:allowBackup="false" android:usesCleartextTraffic="true"',
                    'android:allowBackup="false" android:usesCleartextTraffic="false" android:debuggable="true"',
                    'android:allowBackup="false" android:usesCleartextTraffic="false" android:networkSecurityConfig="@xml/config"'):
            with self.subTest(app=app), self.assertRaises(ValueError):
                policy.verify(manifest(app=app))


if __name__ == "__main__":
    unittest.main()

import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("verify_apk_manifest", Path(__file__).with_name("verify-apk-manifest.py"))
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


def callback(name, scheme):
    return f'''<activity android:name="{name}" android:exported="true">
    <intent-filter><action android:name="android.intent.action.VIEW"/>
    <category android:name="android.intent.category.DEFAULT"/>
    <category android:name="android.intent.category.BROWSABLE"/>
    <data android:scheme="{scheme}" android:host="firebase.auth" android:path="/"/>
    </intent-filter></activity>'''


REQUIRED_ACTIVITIES = '''<activity android:name=".MainActivity" android:exported="true">
    <intent-filter><action android:name="android.intent.action.MAIN"/>
    <category android:name="android.intent.category.LAUNCHER"/></intent-filter>
    <intent-filter><action android:name="android.intent.action.VIEW"/>
    <category android:name="android.intent.category.DEFAULT"/>
    <category android:name="android.intent.category.BROWSABLE"/>
    <data android:scheme="tayarai"/></intent-filter></activity>''' + callback(
    policy.GENERIC_IDP[1], "genericidp") + callback(policy.RECAPTCHA[1], "recaptcha")


def manifest(extra="", app='android:allowBackup="false" android:usesCleartextTraffic="false"',
             package=policy.PACKAGE, components=REQUIRED_ACTIVITIES):
    return f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{package}">
      <uses-permission android:name="android.permission.INTERNET"/>{extra}<application {app}>{components}</application>
    </manifest>'''


class ManifestPolicyTests(unittest.TestCase):
    def test_accepts_reviewed_launcher_and_firebase_callbacks(self):
        result = policy.verify(manifest())
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["reviewed_exported_component_count"], 3)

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

    def test_unreviewed_exports_fail_for_each_component_kind(self):
        for tag in policy.COMPONENTS:
            with self.subTest(tag=tag), self.assertRaisesRegex(ValueError, "Unreviewed exported"):
                policy.verify(manifest(components=REQUIRED_ACTIVITIES + f'<{tag} android:name=".Unsafe" android:exported="true"/>'))

    def test_implicit_export_and_duplicate_component_fail_closed(self):
        for xml, message in (
            ('<receiver android:name=".Implicit"/>', 'export must be explicit'),
            ('<activity android:name=".MainActivity" android:exported="false"/>', 'duplicate'),
        ):
            with self.subTest(xml=xml), self.assertRaisesRegex(ValueError, message):
                policy.verify(manifest(components=REQUIRED_ACTIVITIES + xml))

    def test_required_callback_must_remain_exported(self):
        with self.assertRaisesRegex(ValueError, "launcher/Firebase auth callback missing"):
            policy.verify(manifest(components=REQUIRED_ACTIVITIES.replace(
                f'{policy.RECAPTCHA[1]}" android:exported="true"', f'{policy.RECAPTCHA[1]}" android:exported="false"')))

    def test_exported_callback_cannot_accept_wildcard_or_extra_intent(self):
        with self.assertRaisesRegex(ValueError, "intent filters differ"):
            policy.verify(manifest(components=REQUIRED_ACTIVITIES.replace('android:host="firebase.auth"', 'android:host="*"')))
        with self.assertRaisesRegex(ValueError, "intent filters differ"):
            policy.verify(manifest(components=REQUIRED_ACTIVITIES.replace(
                'android:scheme="tayarai"/>', 'android:scheme="tayarai"/><data android:scheme="http"/>')))

    def test_signature_protected_exports_are_preserved(self):
        for (tag, name), permission in policy.REVIEWED_EXPORTS.items():
            if permission is None:
                continue
            with self.subTest(name=name):
                protected = f'<{tag} android:name="{name}" android:exported="true" android:permission="{permission}"/>'
                self.assertEqual(policy.verify(manifest(components=REQUIRED_ACTIVITIES + protected))["reviewed_exported_component_count"], 4)
                with self.assertRaisesRegex(ValueError, "permission differs"):
                    policy.verify(manifest(components=REQUIRED_ACTIVITIES + protected.replace(permission, "android.permission.INTERNET")))

    def test_custom_task_affinity_fails_even_if_activity_not_exported(self):
        app = 'android:allowBackup="false" android:usesCleartextTraffic="false" android:taskAffinity=".foo"'
        with self.assertRaisesRegex(ValueError, "Custom application task affinity"):
            policy.verify(manifest(app=app))
        with self.assertRaisesRegex(ValueError, "Custom task affinity"):
            policy.verify(manifest(components=REQUIRED_ACTIVITIES + '<activity android:name=".BrowserProxyActivity" android:exported="false" android:taskAffinity=".webContainer"/>'))
        self.assertEqual(policy.verify(manifest(components=REQUIRED_ACTIVITIES + '<activity android:name=".Internal" android:exported="false" android:taskAffinity=""/>'))["status"], "passed")


if __name__ == "__main__":
    unittest.main()

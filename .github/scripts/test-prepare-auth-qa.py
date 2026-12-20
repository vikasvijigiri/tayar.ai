import base64
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().with_name("prepare-auth-qa.py")
spec = importlib.util.spec_from_file_location("auth_qa", SCRIPT)
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)


def config(project, number, package="ai.tayar.adaptive", web_client_id=None):
    if web_client_id is None:
        web_client_id = f"{number}-synthetic.apps.googleusercontent.com"
    return {
        "project_info": {"project_id": project, "project_number": number},
        "client": [{
            "client_info": {
                "mobilesdk_app_id": f"1:{number}:android:123abc",
                "android_client_info": {"package_name": package},
            },
            "oauth_client": [
                {"client_id": f"{number}-android.apps.googleusercontent.com", "client_type": 1},
                {"client_id": web_client_id, "client_type": 3},
            ],
        }],
    }


class NativeQaTests(unittest.TestCase):
    def test_accepts_distinct_config(self):
        result = qa.validated_qa_config(config("prod", "1"), config("qa", "2"), "https://qa.example.org/")
        self.assertEqual(result[1], "https://qa.example.org")
        self.assertEqual(result[2], "2-synthetic.apps.googleusercontent.com")

    def test_rejects_shared_project_identity(self):
        for candidate in [config("prod", "2"), config("qa", "1"), config("", "2")]:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                qa.validated_qa_config(config("prod", "1"), candidate, "https://qa.example.org")

    def test_rejects_untrusted_origin(self):
        for url in ["", "http://qa.example.org", "https://tayar-ai-api.onrender.com", "https://TAYAR-AI-API.onrender.com.", "https://QA.example.org/path",
                    "https://qa.example.org\nAUTH_QA_CONFIG_VERIFIED=true", "https://localhost", "https://user@qa.example.org"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                qa.validated_qa_config(config("prod", "1"), config("qa", "2"), url)

    def test_rejects_wrong_android_package(self):
        with self.assertRaises(ValueError):
            qa.validated_qa_config(config("prod", "1"), config("qa", "2", "some.other.app"), "https://qa.example.org")

    def test_rejects_qa_project_env_injection(self):
        for project, number in [("qa\nEXPO_PUBLIC_AUTH_ENVIRONMENT=production", "2"), ("qa", "2\nBAD=true")]:
            with self.subTest(project=project, number=number), self.assertRaises(ValueError):
                qa.validated_qa_config(config("prod", "1"), config(project, number), "https://qa.example.org")

    def test_rejects_native_app_id_from_other_project(self):
        candidate = config("qa", "2")
        candidate["client"][0]["client_info"]["mobilesdk_app_id"] = "1:1:android:123abc"
        with self.assertRaises(ValueError):
            qa.validated_qa_config(config("prod", "1"), candidate, "https://qa.example.org")

    def test_rejects_missing_web_client(self):
        candidate = config("qa", "2")
        candidate["client"][0]["oauth_client"].pop()
        with self.assertRaises(ValueError):
            qa.validated_qa_config(config("prod", "1"), candidate, "https://qa.example.org")

    def test_rejects_ambiguous_web_client(self):
        candidate = config("qa", "2")
        candidate["client"][0]["oauth_client"].append({"client_id": "2-alternate.apps.googleusercontent.com", "client_type": 3})
        with self.assertRaises(ValueError):
            qa.validated_qa_config(config("prod", "1"), candidate, "https://qa.example.org")

    def test_web_client_must_come_from_matching_android_client(self):
        candidate = config("qa", "2")
        candidate["client"][0]["oauth_client"].pop()
        candidate["client"].append(config("qa", "2", "other.app")["client"][0])
        with self.assertRaises(ValueError):
            qa.validated_qa_config(config("prod", "1"), candidate, "https://qa.example.org")

    def test_rejects_invalid_or_production_oauth(self):
        for web_id in ["", "ordinary-unknown-client", "2-a.apps.googleusercontent.com\nBAD=true",
                       "1-alternate.apps.googleusercontent.com", "1-synthetic.apps.googleusercontent.com",
                       "1019590571254-nonqa.apps.googleusercontent.com"]:
            with self.subTest(web_id=web_id), self.assertRaises(ValueError):
                qa.validated_qa_config(config("prod", "1"), config("qa", "2", web_client_id=web_id), "https://qa.example.org")

    def test_rejects_oauth_registered_to_different_production_client(self):
        candidate = config("prod", "1")
        candidate["client"].append(config("prod", "1", "different.app", "4-shared.apps.googleusercontent.com")["client"][0])
        with self.assertRaises(ValueError):
            qa.validated_qa_config(candidate, config("qa", "2", web_client_id="4-shared.apps.googleusercontent.com"), "https://qa.example.org")

    def test_public_build_config_must_match_native(self):
        candidate = config("qa", "2")
        settings = {
            "QA_PUBLIC_FIREBASE_PROJECT_ID": "qa",
            "QA_PUBLIC_FIREBASE_PROJECT_NUMBER": "2",
            "QA_PUBLIC_GOOGLE_WEB_CLIENT_ID": "2-synthetic.apps.googleusercontent.com",
        }
        expected = ("qa", "2", "2-synthetic.apps.googleusercontent.com")
        self.assertEqual(qa.public_build_config(candidate, expected[2], settings), expected)
        for key in settings:
            with self.subTest(key=key), self.assertRaises(ValueError):
                qa.public_build_config(candidate, expected[2], dict(settings, **{key: "unrelated"}))

    def test_main_binds_verified_build_environment_and_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "mobile").mkdir()
            env_file = root / "github-env"
            qa_config = config("qa", "2")
            qa_config["client"][0]["api_key"] = [{"current_key": "dummy-key-never-print"}]
            encode = lambda value: base64.b64encode(json.dumps(value).encode()).decode()
            env = dict(os.environ,
                       GOOGLE_SERVICES_JSON_B64=encode(config("prod", "1")),
                       QA_GOOGLE_SERVICES_JSON_B64=encode(qa_config),
                       QA_API_BASE_URL="https://qa.example.org/",
                       QA_PUBLIC_FIREBASE_PROJECT_ID="qa",
                       QA_PUBLIC_FIREBASE_PROJECT_NUMBER="2",
                       QA_PUBLIC_GOOGLE_WEB_CLIENT_ID="2-synthetic.apps.googleusercontent.com",
                       GITHUB_ENV=str(env_file))
            completed = subprocess.run([sys.executable, str(SCRIPT)], cwd=root, env=env, text=True, capture_output=True, check=True)
            saved_config = root / "mobile/google-services.json"
            self.assertEqual(json.loads(saved_config.read_text()), qa_config)
            self.assertEqual(saved_config.stat().st_mode & 0o777, 0o600)
            self.assertEqual(env_file.read_text().splitlines(), [
                "EXPO_PUBLIC_API_BASE_URL=https://qa.example.org",
                "EXPO_PUBLIC_AUTH_ENVIRONMENT=qa",
                "EXPO_PUBLIC_FIREBASE_PROJECT_ID=qa",
                "EXPO_PUBLIC_FIREBASE_PROJECT_NUMBER=2",
                "EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID=2-synthetic.apps.googleusercontent.com",
                "AUTH_QA_CONFIG_VERIFIED=true",
            ])
            self.assertNotIn("dummy-key-never-print", completed.stdout + completed.stderr + env_file.read_text())
            self.assertNotIn("2-synthetic.apps.googleusercontent.com", completed.stdout + completed.stderr)


if __name__ == "__main__":
    unittest.main()

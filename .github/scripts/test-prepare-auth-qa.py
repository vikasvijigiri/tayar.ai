import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("auth_qa", Path(__file__).with_name("prepare-auth-qa.py"))
qa = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qa)

def config(project, number, package="ai.tayar.adaptive"):
    return {"project_info": {"project_id": project, "project_number": number},
            "client": [{"client_info": {"android_client_info": {"package_name": package}}}]}

class NativeQaTests(unittest.TestCase):
    def test_accepts_distinct_config(self):
        result = qa.validated_qa_config(config("prod", "1"), config("qa", "2"), "https://qa.example.org/")
        self.assertEqual(result[1], "https://qa.example.org")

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

if __name__ == "__main__":
    unittest.main()

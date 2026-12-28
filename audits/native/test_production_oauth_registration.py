import copy
import unittest

from verify_production_oauth_registration import NUMBER, PACKAGE, PROJECT, WEB_CLIENT, verify

DIGEST = "ab" * 20
REPORT = "Signer #1 certificate SHA-1 digest: " + DIGEST
CONFIG = {
    "project_info": {"project_id": PROJECT, "project_number": NUMBER},
    "client": [{
        "client_info": {
            "mobilesdk_app_id": f"1:{NUMBER}:android:abc123",
            "android_client_info": {"package_name": PACKAGE},
        },
        "oauth_client": [
            {"client_type": 1, "android_info": {"package_name": PACKAGE, "certificate_hash": DIGEST}},
            {"client_type": 3, "client_id": WEB_CLIENT},
        ],
    }],
}


class ProductionOAuthRegistrationTests(unittest.TestCase):
    def test_valid(self):
        verify(CONFIG, REPORT)
        verify(CONFIG, "V3.0 Signer: certificate SHA-1 digest: " + ":".join(["AB"] * 20))

    def test_wrong_signer_and_multiple_signers(self):
        for report in ("", REPORT.replace(DIGEST, "cd" * 20), REPORT + "\n" + REPORT,
                       REPORT.replace("SHA-1", "SHA-256"), REPORT.replace(DIGEST, "ab" * 19)):
            with self.subTest(report=report), self.assertRaises(ValueError):
                verify(CONFIG, report)

    def test_project_and_package_mismatch(self):
        for key in ("project_id", "project_number"):
            c = copy.deepcopy(CONFIG)
            c["project_info"][key] = "wrong"
            with self.assertRaises(ValueError):
                verify(c, REPORT)
        c = copy.deepcopy(CONFIG)
        c["client"][0]["client_info"]["android_client_info"]["package_name"] = "other.app"
        with self.assertRaises(ValueError):
            verify(c, REPORT)

    def test_missing_android_or_web_client(self):
        for index in (0, 1):
            c = copy.deepcopy(CONFIG)
            del c["client"][0]["oauth_client"][index]
            with self.assertRaises(ValueError):
                verify(c, REPORT)

    def test_wrong_certificate_or_web_id(self):
        for index, key in ((0, "certificate_hash"), (1, "client_id")):
            c = copy.deepcopy(CONFIG)
            item = c["client"][0]["oauth_client"][index]
            (item["android_info"] if index == 0 else item)[key] = "wrong"
            with self.assertRaises(ValueError):
                verify(c, REPORT)

    def test_duplicate_package_and_malformed_registration(self):
        c = copy.deepcopy(CONFIG)
        c["client"].append(c["client"][0])
        for invalid in (c, {}, None, {"project_info": []}):
            with self.assertRaises(ValueError):
                verify(invalid, REPORT)

    def test_different_registered_android_signer_does_not_mask_match(self):
        c = copy.deepcopy(CONFIG)
        c["client"][0]["oauth_client"].insert(0, {
            "client_type": 1, "android_info": {"package_name": PACKAGE, "certificate_hash": "cd" * 20},
        })
        verify(c, REPORT)


if __name__ == "__main__":
    unittest.main()

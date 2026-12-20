"""Regression fixtures include the current SDK's actual signer label."""
import unittest
from verify_production_certificate import verify

DIGEST = "ab" * 32
OTHER = "cd" * 32

class ProductionCertificateTests(unittest.TestCase):
    def test_supported_formats(self):
        for label in ("Signer #1 certificate", "Signer certificate",
                      "V3.0 Signer: certificate", "V2 Signer: certificate"):
            with self.subTest(label=label):
                verify(f"{label} SHA-256 digest: {DIGEST}", DIGEST)
    def test_colon_and_uppercase(self):
        verify("Signer #1 certificate SHA-256 digest: " + ":".join(["AB"] * 32), DIGEST)
    def test_missing_or_wrong(self):
        for report in ("", f"V3.0 Signer: certificate SHA-256 digest: {OTHER}",
                       f"V3.0 Signer: public key SHA-256 digest: {DIGEST}"):
            with self.subTest(report=report), self.assertRaises(ValueError):
                verify(report, DIGEST)
    def test_multiple_signers(self):
        for other in (DIGEST, OTHER, "malformed"):
            report = f"Signer #1 certificate SHA-256 digest: {DIGEST}\nSigner #2 certificate SHA-256 digest: {other}"
            with self.subTest(other=other), self.assertRaises(ValueError):
                verify(report, DIGEST)
    def test_malformed_digest(self):
        for digest in ("ab" * 31, ":" + DIGEST, "a:" * 32, DIGEST + "ff"):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                verify(f"Signer #1 certificate SHA-256 digest: {digest}", DIGEST)
    def test_invalid_expected(self):
        with self.assertRaises(ValueError):
            verify(f"Signer #1 certificate SHA-256 digest: {DIGEST}", "")

if __name__ == "__main__":
    unittest.main()

import importlib.util
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

spec = importlib.util.spec_from_file_location("publisher", Path(__file__).with_name("publish-device-visual-evidence.py"))
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


def chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))


def image():
    return (p.MAGIC + chunk(b"IHDR", struct.pack(">IIBBBBB", 320, 640, 8, 2, 0, 0, 0))
            + chunk(b"tEXt", b"private-key\x00discard-me") + chunk(b"IDAT", zlib.compress(b"\x00" * (320*3+1)*640))
            + chunk(b"IEND", b""))


class SyntheticVisualTests(unittest.TestCase):
    def test_only_named_screens_and_no_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir()
            for name in p.SCREENS:
                (private / (name + ".png")).write_bytes(image())
            (private / "otp.png").write_bytes(image())
            (private / "raw.log").write_text("private")
            profile = {"scope":"local_firebase_emulators_only", "production_release_acceptance":False, "resolution":"320x640"}
            env = {"APP_ENVIRONMENT":"qa-device-emulator", "FIREBASE_PROJECT_ID":"demo-tayar-device",
                   "FIREBASE_AUTH_EMULATOR_HOST":"127.0.0.1:9099","FIRESTORE_EMULATOR_HOST":"127.0.0.1:8080"}
            result = p.collect(private, root / "public", profile, env)
            self.assertEqual(len(result["screens"]), 9)
            self.assertEqual({x.stem for x in (root/"public").iterdir()}, set(p.SCREENS))
            self.assertNotIn(b"discard-me", (root/"public"/"today.png").read_bytes())
            with self.assertRaises(ValueError):
                p.collect(private, root / "bad", profile, {**env, "FIREBASE_PROJECT_ID": "production"})
            (private/"today.png").unlink()
            with self.assertRaises(ValueError):
                p.collect(private, root/"missing", profile, env)
            self.assertFalse((root/"missing").exists())

    def test_today_diagnostic_is_explicit_and_never_exports_other_screens(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            private = root / "private"
            private.mkdir()
            for name in ("today", "learn", "otp"):
                (private / (name + ".png")).write_bytes(image())
            profile = {"scope":"local_firebase_emulators_only", "production_release_acceptance":False, "resolution":"320x640"}
            env = {"APP_ENVIRONMENT":"qa-device-emulator", "FIREBASE_PROJECT_ID":"demo-tayar-device",
                   "FIREBASE_AUTH_EMULATOR_HOST":"127.0.0.1:9099","FIRESTORE_EMULATOR_HOST":"127.0.0.1:8080"}
            result = p.collect(private, root / "diagnostic", profile, env, today_diagnostic=True)
            self.assertEqual(result["scope"], "synthetic_today_diagnostic_only")
            self.assertFalse(result["production_release_acceptance"])
            self.assertEqual([entry["screen"] for entry in result["screens"]], ["today"])
            self.assertEqual([path.name for path in (root / "diagnostic").iterdir()], ["today.png"])
            with self.assertRaises(ValueError):
                p.collect(private, root / "full", profile, env)
            with self.assertRaises(ValueError):
                p.collect(private, root / "bad", profile, {**env, "APP_ENVIRONMENT":"production"}, today_diagnostic=True)
            (private / "today.png").unlink()
            with self.assertRaises(ValueError):
                p.collect(private, root / "missing", profile, env, today_diagnostic=True)
            self.assertFalse((root / "missing").exists())

    def test_png_crc_and_trailing_payload_rejected(self):
        with self.assertRaises(ValueError):
            p.sanitize_png(image() + b"secret")
        raw = bytearray(image())
        raw[25] ^= 1
        with self.assertRaises(ValueError):
            p.sanitize_png(bytes(raw))


if __name__ == "__main__":
    unittest.main()

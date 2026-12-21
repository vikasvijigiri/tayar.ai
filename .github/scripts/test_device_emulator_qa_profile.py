"""Pure test doubles: no real adb process or external credentials."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location(
    "profile", Path(__file__).with_name("device-emulator-qa-profile.py")
)
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)


class FakeAdb:
    def __init__(self, api="35"):
        self.api = api
        self.qemu = "1"
        self.size = "Physical size: 1080x1920"
        self.density = "Physical density: 420"
        self.font = "1.0"
        self.writes = []
        self.apply_writes = True

    def __call__(self, *args):
        if args in (("getprop", "ro.kernel.qemu"), ("getprop", "ro.boot.qemu")):
            return self.qemu
        if args == ("getprop", "ro.build.version.sdk"):
            return self.api
        if args == ("wm", "size"):
            return self.size
        if args == ("wm", "density"):
            return self.density
        if args == ("settings", "get", "system", "font_scale"):
            return self.font
        self.writes.append(args)
        if self.apply_writes:
            if args[:2] == ("wm", "size"):
                self.size += "\nOverride size: " + args[-1]
            elif args[:2] == ("wm", "density"):
                self.density += "\nOverride density: " + args[-1]
            elif args[:4] == ("settings", "put", "system", "font_scale"):
                self.font = args[-1]
            else:
                raise AssertionError("Unexpected command")
        return ""


class ProfilesTests(unittest.TestCase):
    def test_default_keeps_existing_device_settings(self):
        shell = FakeAdb()
        record = profile.configure("api35_default", shell)
        self.assertEqual(shell.writes, [])
        self.assertEqual(record["api"], 35)
        self.assertEqual(record["resolution"], "1080x1920")
        self.assertFalse(record["production_release_acceptance"])

    def test_compact_api29_and_large_font_profiles(self):
        for name, api, resolution in (
            ("api29_compact", 29, "320x720"), ("api35_large_font", 35, "480x960"),
        ):
            with self.subTest(name=name):
                shell = FakeAdb(str(api))
                record = profile.configure(name, shell)
                self.assertEqual(record["resolution"], resolution)
                self.assertEqual(record["density_dpi"], 160)
                self.assertEqual(record["font_scale"], "1.30")
                self.assertEqual(len(shell.writes), 3)

    def test_non_emulator_refused_before_settings_modified(self):
        shell = FakeAdb()
        shell.qemu = "0"
        with self.assertRaises(ValueError):
            profile.configure("api35_large_font", shell)
        self.assertEqual(shell.writes, [])

    def test_wrong_sdk_refused_before_settings_modified(self):
        shell = FakeAdb("35")
        with self.assertRaises(ValueError):
            profile.configure("api29_compact", shell)
        self.assertEqual(shell.writes, [])

    def test_ignored_settings_changes_are_not_accepted(self):
        shell = FakeAdb("29")
        shell.apply_writes = False
        with self.assertRaises(ValueError):
            profile.configure("api29_compact", shell)

    def test_ambiguous_display_state_is_rejected(self):
        shell = FakeAdb()
        shell.size += "\nOverride size: 320x720\nOverride size: 480x960"
        with self.assertRaises(ValueError):
            profile.configure("api35_default", shell)

    def test_default_unset_font_setting_does_not_claim_numeric_measurement(self):
        shell = FakeAdb()
        shell.font = "null"
        self.assertIsNone(profile.configure("api35_default", shell)["font_scale"])
        self.assertEqual(shell.writes, [])

    def test_invalid_font_scale_is_rejected(self):
        for value in ("", "NaN", "Infinity", "0", "99"):
            with self.subTest(value=value):
                shell = FakeAdb()
                shell.font = value
                with self.assertRaises(ValueError):
                    profile.configure("api35_default", shell)


if __name__ == "__main__":
    unittest.main()

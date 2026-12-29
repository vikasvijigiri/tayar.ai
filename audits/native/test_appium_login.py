"""Regression fixtures for real-viewport login accessibility assertions."""
import importlib.util
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


spec = importlib.util.spec_from_file_location("appium_login", Path(__file__).parent / "appium-login.py")
appium = importlib.util.module_from_spec(spec)
spec.loader.exec_module(appium)

P = appium.PACKAGE


def page(button="", *, available=True, display=True, bounds="[10,300][350,380]"):
    action = ""
    if button:
        action = f'<node package="{P}" displayed="{str(display).lower()}" bounds="{bounds}" enabled="{str(available).lower()}" clickable="true"><node package="{P}" displayed="{str(display).lower()}" bounds="[50,310][300,370]" text="{button}"/></node>'
    return ET.fromstring(f'<hierarchy><node package="{P}" displayed="true" scrollable="true" bounds="[0,40][360,700]">{action}</node></hierarchy>')


class AppiumLoginContractTests(unittest.TestCase):
    def test_heading_line_break_is_semantically_exact(self):
        root = ET.fromstring(f'<hierarchy><node package="{P}" displayed="true" bounds="[0,40][360,120]" text="Your exam journey&#10;starts here"/></hierarchy>')
        self.assertEqual(len(appium.labelled(root, appium.HEADING)), 1)
        self.assertFalse(appium.labelled(root, "Your exam journey"))

    def test_scrolls_to_separate_action_instead_of_demanding_both_at_once(self):
        current = [page("Continue")]
        scrolls = []

        def scroll(region):
            scrolls.append(region)
            current[0] = page("Continue with Google")

        self.assertEqual(appium.find_action("Continue", lambda: current[0], scroll), 0)
        self.assertEqual(appium.find_action("Continue with Google", lambda: current[0], scroll), 1)
        self.assertEqual(scrolls, [{"left": 36, "top": 106, "width": 288, "height": 528}])

    def test_disabled_and_offscreen_actions_are_not_passes(self):
        self.assertFalse(appium.actionable(page("Continue", available=False), "Continue"))
        self.assertFalse(appium.actionable(page("Continue", display=False), "Continue"))

    def test_scroll_bound_fails_closed_missing_action(self):
        root = page("Continue")
        scrolls = []
        with self.assertRaisesRegex(AssertionError, "Missing visible accessible action"):
            appium.find_action("Continue with Google", lambda: root, scrolls.append)
        self.assertEqual(len(scrolls), appium.MAX_SCROLLS)

    def test_wrong_package_cannot_supply_a_login_action(self):
        root = ET.fromstring(f'<hierarchy><node package="foreign.package" displayed="true" bounds="[1,1][9,9]" text="Continue" enabled="true" clickable="true"/></hierarchy>')
        self.assertFalse(appium.actionable(root, "Continue"))

    def test_density_override_is_effective_and_malformed_values_fail(self):
        self.assertEqual(appium.effective_density("Physical density: 420\nOverride density: 160\n"), 160)
        self.assertEqual(appium.effective_density("Physical density: 320\n"), 320)
        for output in ("Override density: 160", "Physical density: 0",
                       "Physical density: 320\nPhysical density: 160",
                       "Physical density: 320\ninvalid"):
            with self.subTest(output=output), self.assertRaises(ValueError):
                appium.effective_density(output)

    def test_target_uses_clickable_parent_and_effective_density(self):
        root = page("Continue", bounds="[10,300][110,396]")
        self.assertEqual(appium.measured_target(root, "Continue", 320),
                         {"width_dp": 50.0, "height_dp": 48.0})
        self.assertIsNone(appium.measured_target(root, "Continue", 321))
        self.assertIsNone(appium.measured_target(page("Continue", available=False), "Continue", 160))
        with self.assertRaises(ValueError):
            appium.measured_target(root, "Continue", 0)

    def test_scroll_to_full_target_instead_of_accepting_clipped_target(self):
        current = [page("Continue", bounds="[10,300][350,335]")]
        measurements = {}
        def scroll(_region):
            current[0] = page("Continue", bounds="[10,300][350,348]")
        self.assertEqual(appium.find_action("Continue", lambda: current[0], scroll,
                                          density=160, dimensions=measurements), 1)
        self.assertEqual(measurements["Continue"], {"width_dp": 340.0, "height_dp": 48.0})

    def test_refuses_undersized_target_even_if_clickable(self):
        root = page("Continue", bounds="[10,300][350,347]")
        with self.assertRaisesRegex(AssertionError, "48dp touch target"):
            appium.find_action("Continue", lambda: root, lambda _: None, density=160)

    def test_empty_root_refuses_scroll(self):
        with self.assertRaisesRegex(AssertionError, "Login scroll surface"):
            appium.find_action("Continue", lambda: ET.fromstring("<hierarchy/>"), lambda _: None)


if __name__ == "__main__":
    unittest.main()


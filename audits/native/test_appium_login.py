"""Regression fixtures for real-viewport login accessibility assertions."""
import importlib.util
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


spec = importlib.util.spec_from_file_location("appium_login", Path(__file__).parent / "appium-login.py")
appium = importlib.util.module_from_spec(spec)
spec.loader.exec_module(appium)

P = appium.PACKAGE


def page(button="", *, available=True, display=True):
    action = ""
    if button:
        action = f'<node package="{P}" displayed="{str(display).lower()}" bounds="[10,300][350,380]" enabled="{str(available).lower()}" clickable="true"><node package="{P}" displayed="{str(display).lower()}" bounds="[50,310][300,370]" text="{button}"/></node>'
    return ET.fromstring(f'<hierarchy><node package="{P}" displayed="true" scrollable="true" bounds="[0,40][360,700]">{action}</node></hierarchy>')


class AppiumLoginContractTests(unittest.TestCase):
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

    def test_empty_root_refuses_scroll(self):
        with self.assertRaisesRegex(AssertionError, "Login scroll surface"):
            appium.find_action("Continue", lambda: ET.fromstring("<hierarchy/>"), lambda _: None)


if __name__ == "__main__":
    unittest.main()

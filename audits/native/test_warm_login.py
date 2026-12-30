"""Unit tests for the warmed native performance evidence parser."""
import runpy
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

impl=runpy.run_path(str(Path(__file__).with_name("warm-login.py")))

class WarmLoginTests(unittest.TestCase):
    def test_summary_measured(self):
        r=impl["parse_gfxinfo"]("Total frames rendered: 100\nJanky frames: 4 (4.00%)\n95th percentile: 15ms\n")
        self.assertEqual(r["status"],"measured")
        self.assertEqual(r["janky_fraction"],0.04)
        self.assertTrue(r["diagnostic_target_met"])

    def test_regressions_and_insufficient_samples(self):
        self.assertFalse(impl["parse_gfxinfo"]("Total frames rendered: 100\nJanky frames: 20 (20%)\n95th percentile: 40ms\n")["diagnostic_target_met"])
        self.assertIsNone(impl["parse_gfxinfo"]("Total frames rendered: 5\nJanky frames: 0 (0%)\n95th percentile: 8ms\n")["diagnostic_target_met"])
        self.assertEqual(impl["parse_gfxinfo"]("Total frames rendered: 5\nJanky frames: 6\n95th percentile: 8ms\n")["status"],"unavailable")
        self.assertEqual(impl["parse_gfxinfo"]("Total frames rendered: 5\n")["status"],"unavailable")

    def test_uses_only_visible_clickable_login_action(self):
        root=ET.fromstring('<hierarchy><node package="ai.tayar.adaptive" text="Your exam journey starts here" bounds="[0,0][500,100]"/><node package="ai.tayar.adaptive" clickable="true" enabled="true" bounds="[30,300][470,350]"><node package="ai.tayar.adaptive" text="Continue" bounds="[100,305][400,342]"/></node></hierarchy>')
        self.assertEqual(impl["continue_center"](root),(250,325))
        self.assertIsNone(impl["scroll_area"](root))
        with self.assertRaises(ValueError):
            impl["continue_center"](ET.fromstring('<hierarchy><node package="ai.tayar.adaptive" text="Continue" clickable="true" enabled="true" bounds="[30,300][470,350]"/></hierarchy>'))

if __name__=="__main__":
    unittest.main()

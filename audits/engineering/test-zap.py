import runpy
import unittest
from pathlib import Path

evaluate = runpy.run_path(str(Path(__file__).with_name("check-zap.py")))["evaluate"]


class ExceptionTests(unittest.TestCase):
    def report(self, uri="http://127.0.0.1:8000/", rule="10049", risk="1"):
        return {"site": [{"alerts": [{"pluginid": rule, "riskcode": risk, "instances": [{"uri": uri}]}]}]}

    def test_only_reviewed_warning_accepted(self):
        self.assertTrue(evaluate(self.report(), 2)[1])
        self.assertTrue(evaluate(self.report(risk="0"), 2)[1])
        self.assertFalse(evaluate(self.report(uri="http://127.0.0.1:8000/v1/me", risk="0"), 2)[1])
        self.assertFalse(evaluate(self.report(rule="10020"), 2)[1])
        self.assertFalse(evaluate(self.report(risk="2"), 2)[1])
        self.assertFalse(evaluate(self.report(uri="http://127.0.0.1:8000/v1/me"), 2)[1])
        self.assertFalse(evaluate(self.report(), 3)[1])
        self.assertFalse(evaluate({"site": [{"alerts": []}]}, 2)[1])


if __name__ == "__main__":
    unittest.main()

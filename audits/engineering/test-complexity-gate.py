import unittest

from complexity_gate import read_complexity, violations


def func(name, complexity, **extra):
    return {"type": "function", "name": name, "complexity": complexity, **extra}


class GateTest(unittest.TestCase):
    def test_existing_debt_and_new_regression(self):
        path = "backend/app/main.py"
        source = {path: [func("old", 40), func("new", 31), func("good", 30)]}
        self.assertEqual(violations(read_complexity(source), {path + ":old": 40}),
                         [(path + ":new", 31, 30)])

    def test_ratchet_detects_inherited_regression(self):
        path = "backend/app/main.py"
        self.assertEqual(violations(read_complexity({path: [func("old", 41)]}),
                                    {path + ":old": 40}), [(path + ":old", 41, 40)])

    def test_method_and_closure_not_ignored(self):
        path = "backend/app/main.py"
        method = {"type": "method", "name": "process", "classname": "Worker", "complexity": 31}
        record = {"type": "class", "name": "Worker", "complexity": 15, "methods": [method]}
        measured = read_complexity({path: [record, method, func("outer", 1, closures=[func("nested", 32)])]})
        self.assertEqual(len(violations(measured, {})), 2)

    def test_empty_or_malformed_report_fails(self):
        for bad in ({}, [], {"backend/app/a.py": []}, {"backend/app/a.py": [{"error": "syntax"}]}):
            with self.assertRaises(ValueError):
                read_complexity(bad)

    def test_invalid_baseline_fails(self):
        with self.assertRaises(ValueError):
            violations({"backend/app/a.py:f": 31}, {"backend/app/a.py:f": 30})


if __name__ == "__main__":
    unittest.main()

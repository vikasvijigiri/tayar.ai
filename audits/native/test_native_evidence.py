"""Fixture regression tests for fail-closed native evidence parsing (no emulator required)."""
import importlib.util
import sqlite3
from pathlib import Path
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).parent / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


atf = load("atf_evidence", "check-atf.py")
junit = load("auth_junit", "sanitize-auth-junit.py")
perfetto = load("perfetto_evidence", "analyze-perfetto.py")

ATF_PASS = f"""INSTRUMENTATION_STATUS: class={atf.TEST_CLASS}
INSTRUMENTATION_STATUS: test={atf.TEST_NAME}
INSTRUMENTATION_STATUS_CODE: 1
INSTRUMENTATION_STATUS: class={atf.TEST_CLASS}
INSTRUMENTATION_STATUS: test={atf.TEST_NAME}
INSTRUMENTATION_STATUS_CODE: 0
INSTRUMENTATION_RESULT: stream=

OK (1 test)

INSTRUMENTATION_CODE: -1
"""


class AtfEvidenceTests(unittest.TestCase):
    def test_passed_test(self):
        self.assertEqual(atf.summarize(ATF_PASS)["tests"], 1)

    def test_missing_identity_zero_or_failed_tests_rejected(self):
        for invalid in (
            ATF_PASS.replace(atf.TEST_NAME, "other"),
            ATF_PASS.replace("STATUS_CODE: 0", "STATUS_CODE: -2"),
            ATF_PASS.replace("OK (1 test)", "OK (0 tests)"),
            ATF_PASS.replace("INSTRUMENTATION_CODE: -1", "INSTRUMENTATION_CODE: 0"),
            ATF_PASS.replace("OK (1 test)", "OK (1 test)\nINSTRUMENTATION_FAILED"),
            ATF_PASS.replace("INSTRUMENTATION_STATUS_CODE: 1", ""),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    atf.summarize(invalid)


class AuthJUnitTests(unittest.TestCase):
    def test_private_values_are_removed(self):
        source = ET.fromstring("""
        <testsuites tests="1" failures="0">
          <testsuite tests="1" failures="0" name="secret-phone">
            <testcase name="secret-otp" classname="secret-class">
              <system-out>secret-output</system-out>
            </testcase>
            <properties><property name="secret" value="private"/></properties>
          </testsuite>
        </testsuites>
        """)
        sanitized, passed = junit.sanitize(source)
        self.assertTrue(passed)
        xml = ET.tostring(sanitized, encoding="unicode")
        self.assertNotIn("secret", xml)
        self.assertNotIn("private", xml)
        self.assertEqual(sanitized.get("tests"), "1")

    def test_failure_retained_without_raw_details(self):
        source = ET.fromstring('<testsuite tests="1" failures="1"><testcase name="123456">'
                               '<failure message="personal-data">private</failure></testcase></testsuite>')
        sanitized, passed = junit.sanitize(source)
        self.assertFalse(passed)
        self.assertEqual(sanitized.get("failures"), "1")
        self.assertNotIn("personal-data", ET.tostring(sanitized, encoding="unicode"))

    def test_empty_and_inconsistent_result_rejected(self):
        for source in ("<testsuite tests='0'/>",
                       "<testsuite tests='1' failures='1'><testcase/></testsuite>",
                       "<testsuites tests='2'><testsuite><testcase/></testsuite></testsuites>"):
            with self.assertRaises(ValueError):
                junit.sanitize(ET.fromstring(source))


class FakeTrace:
    def __init__(self, duration_ns=10_000_000_000, samples=10, frames=3, data_loss=0):
        self.duration = duration_ns
        self.samples = samples
        self.frames = frames
        self.data_loss = data_loss

    def query(self, sql):
        if "trace_end()" in sql:
            row = SimpleNamespace(duration_ns=self.duration)
        elif sql == perfetto.CPU_QUERY:
            row = SimpleNamespace(samples=self.samples, threads=2, cpu_ns=100_000_000, main_cpu_ns=60_000_000)
        elif sql == perfetto.DATA_LOSS_QUERY:
            row = SimpleNamespace(data_loss=self.data_loss)
        elif sql == perfetto.FRAME_QUERY:
            row = SimpleNamespace(frames=self.frames, classified_frames=self.frames, flagged_frames=min(self.frames, 1),
                                  mean_ns=20_000_000, max_ns=30_000_000)
        elif sql == perfetto.FRAME_REASONS_QUERY:
            return iter([SimpleNamespace(samples=1, jank_type="App Deadline Missed")] if self.frames else [])
        else:
            raise AssertionError("Unexpected query")
        return iter([row])


class PerfettoEvidenceTests(unittest.TestCase):
    def test_measured_not_promoted_to_performance_pass(self):
        report = perfetto.analyze(FakeTrace())
        self.assertEqual(report["app_cpu_ms"], 100)
        self.assertEqual(report["trace_duration_ms"], 10000)
        self.assertEqual(report["frame_timeline"]["flagged_jank_samples"], 1)
        self.assertEqual(report["frame_timeline"]["jank_reason_samples"], {"App Deadline Missed": 1})
        self.assertEqual(report["frame_timeline"]["flagged_jank_fraction_of_classified"], 0.3333)
        self.assertEqual(report["performance_acceptance"], "not_evaluated_no_approved_budget")

    def test_missing_optional_frames_are_explicit(self):
        report = perfetto.analyze(FakeTrace(frames=0))
        self.assertEqual(report["frame_timeline"]["status"], "not_available")

    def test_no_process_samples_and_short_traces_are_not_measurements(self):
        for invalid in (FakeTrace(samples=0), FakeTrace(duration_ns=50), FakeTrace(data_loss=1)):
            with self.assertRaises(ValueError):
                perfetto.analyze(invalid)


class SqlFrameTrace:
    """Execute the actual analyzer SQL over a minimal trace-shaped database."""
    def __init__(self, jank_types):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = lambda cursor, row: SimpleNamespace(
            **dict(zip((column[0] for column in cursor.description), row))
        )
        self.db.executescript("""
            CREATE TABLE process(upid INTEGER, pid INTEGER, name TEXT);
            CREATE TABLE actual_frame_timeline_slice(upid INTEGER, dur INTEGER, jank_type TEXT);
            INSERT INTO process VALUES (1, 100, 'ai.tayar.adaptive'), (2, 200, 'surfaceflinger');
            INSERT INTO actual_frame_timeline_slice VALUES (2, 20000000, 'App Deadline Missed');
            INSERT INTO actual_frame_timeline_slice VALUES (1, -1, 'App Deadline Missed');
        """)
        self.db.executemany(
            "INSERT INTO actual_frame_timeline_slice VALUES (1, 20000000, ?)",
            ((reason,) for reason in jank_types),
        )
        self.base = FakeTrace()

    def query(self, sql):
        if sql in {perfetto.FRAME_QUERY, perfetto.FRAME_REASONS_QUERY}:
            return self.db.execute(sql)
        return self.base.query(sql)


class FrameReasonTests(unittest.TestCase):
    def report(self, reasons):
        trace = SqlFrameTrace(reasons)
        try:
            return perfetto.analyze(trace)["frame_timeline"]
        finally:
            trace.db.close()

    def test_overlapping_causes_are_not_added_as_independent_frames(self):
        frames = self.report([
            "App Deadline Missed, Buffer Stuffing",
            "SurfaceFlinger CPU Deadline Missed, App Deadline Missed",
            "Buffer Stuffing", "None", "Unspecified", None, "",
        ])
        self.assertEqual(frames["surface_frame_samples"], 7)
        self.assertEqual(frames["classified_samples"], 4)
        self.assertEqual(frames["flagged_jank_samples"], 3)
        self.assertEqual(frames["jank_classification_status"], "partial")
        self.assertEqual(frames["flagged_jank_fraction_of_classified"], 0.75)
        self.assertEqual(frames["jank_reason_samples"], {
            "App Deadline Missed": 2, "Buffer Stuffing": 2,
            "SurfaceFlinger CPU Deadline Missed": 1,
        })

    def test_no_classified_samples_is_not_zero_jank_measurement(self):
        frames = self.report(["Unspecified", None, ""])
        self.assertEqual(frames["jank_classification_status"], "not_available")
        self.assertIsNone(frames["flagged_jank_fraction_of_classified"])

    def test_clean_frames_have_measured_zero_flagged_fraction(self):
        frames = self.report(["None", "None"])
        self.assertEqual(frames["jank_classification_status"], "measured")
        self.assertEqual(frames["flagged_jank_fraction_of_classified"], 0)
        self.assertEqual(frames["jank_reason_samples"], {})

    def test_contradictory_reason_groups_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "Invalid FrameTimeline reason group"):
            self.report(["None, App Deadline Missed"])

    def test_historical_trace_reason_distribution(self):
        # Aggregated application surface reasons derived from the 22 complete
        # samples in Mobile E2E 50384555446 (no raw trace in source control).
        frames = self.report(
            ["Prediction Error, App Deadline Missed, Buffer Stuffing"] * 5
            + ["SurfaceFlinger CPU Deadline Missed, App Deadline Missed, Buffer Stuffing"] * 4
            + ["Buffer Stuffing"] * 4
            + ["SurfaceFlinger CPU Deadline Missed, App Deadline Missed"] * 3
            + ["Prediction Error, App Deadline Missed"] * 2
            + ["Prediction Error, Buffer Stuffing", "App Deadline Missed, Buffer Stuffing",
               "Prediction Error", "SurfaceFlinger CPU Deadline Missed, Buffer Stuffing"]
        )
        self.assertEqual(frames["flagged_jank_samples"], 22)
        self.assertEqual(frames["jank_reason_samples"], {
            "App Deadline Missed": 15, "SurfaceFlinger CPU Deadline Missed": 8,
            "Buffer Stuffing": 16, "Prediction Error": 9,
        })

    def test_missing_reason_rows_are_rejected(self):
        class MissingReasonsTrace(FakeTrace):
            def query(self, sql):
                if sql == perfetto.FRAME_REASONS_QUERY:
                    return iter([])
                return super().query(sql)

        with self.assertRaisesRegex(ValueError, "do not match flagged"):
            perfetto.analyze(MissingReasonsTrace())


if __name__ == "__main__":
    unittest.main()

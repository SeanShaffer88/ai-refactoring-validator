import unittest

from ai_refactoring_validator.differ import compare
from ai_refactoring_validator.models import Outcome, SuiteResult, TestResult


def suite(results):
    return SuiteResult(framework="unittest", command=["x"], exit_code=0, duration=0.1, results=results)


def tr(node, outcome):
    return TestResult(node_id=node, outcome=outcome)


class TestCompare(unittest.TestCase):
    def test_new_failure_flagged(self):
        base = suite({"a": tr("a", Outcome.PASSED), "b": tr("b", Outcome.PASSED)})
        val = suite({"a": tr("a", Outcome.PASSED), "b": tr("b", Outcome.FAILED)})
        comp = compare(base, val)
        self.assertTrue(comp.regressed)
        self.assertEqual(set(comp.new_failures), {"b"})
        self.assertEqual(comp.new_failure_count, 1)

    def test_preexisting_failure_not_regression(self):
        base = suite({"a": tr("a", Outcome.FAILED)})
        val = suite({"a": tr("a", Outcome.FAILED)})
        comp = compare(base, val)
        self.assertFalse(comp.regressed)
        self.assertEqual(set(comp.still_failing), {"a"})

    def test_new_test_failing_counts(self):
        base = suite({})
        val = suite({"new": tr("new", Outcome.ERROR)})
        comp = compare(base, val)
        self.assertTrue(comp.regressed)
        self.assertIn("new", comp.new_failures)

    def test_fixed_test_reported_as_new_pass(self):
        base = suite({"a": tr("a", Outcome.FAILED)})
        val = suite({"a": tr("a", Outcome.PASSED)})
        comp = compare(base, val)
        self.assertFalse(comp.regressed)
        self.assertEqual(set(comp.new_passes), {"a"})

    def test_disappeared_tests_tracked(self):
        base = suite({"a": tr("a", Outcome.PASSED), "gone": tr("gone", Outcome.PASSED)})
        val = suite({"a": tr("a", Outcome.PASSED)})
        comp = compare(base, val)
        self.assertEqual(comp.disappeared, ["gone"])


if __name__ == "__main__":
    unittest.main()

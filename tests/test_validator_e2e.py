import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from ai_refactoring_validator.validator import save_baseline, validate, _load_baseline

CALC = """\
def add(a, b):
    return a + b

def sub(a, b):
    return a - b
"""

TESTS = """\
import unittest

from calc import add, sub


class TestCalc(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)

    def test_sub(self):
        self.assertEqual(sub(5, 3), 2)


if __name__ == "__main__":
    unittest.main()
"""


def make_project(tmp):
    project = os.path.join(tmp, "proj")
    os.makedirs(project)
    with open(os.path.join(project, "calc.py"), "w") as fh:
        fh.write(CALC)
    with open(os.path.join(project, "test_calc.py"), "w") as fh:
        fh.write(TESTS)
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(["git", "add", "-A"], cwd=project, check=True)
    subprocess.run(
        ["git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
        cwd=project,
        check=True,
    )
    return project


def make_patch(project, tmp, new_calc):
    path = os.path.join(project, "calc.py")
    with open(path) as fh:
        original = fh.read()
    with open(path, "w") as fh:
        fh.write(new_calc)
    patch_path = os.path.join(tmp, "edit.diff")
    with open(patch_path, "w") as fh:
        subprocess.run(["git", "diff"], cwd=project, stdout=fh, check=True)
    with open(path, "w") as fh:
        fh.write(original)
    return patch_path


class TestValidateEndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.project = make_project(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def read_calc(self):
        with open(os.path.join(self.project, "calc.py")) as fh:
            return fh.read()

    def test_breaking_patch_is_rejected_and_reverted(self):
        bad = CALC.replace("return a - b", "return a + b + 1")
        patch = make_patch(self.project, self.tmp, bad)
        report = validate(project=self.project, patch=patch, framework="unittest", timeout=120)
        self.assertFalse(report.ok)
        self.assertFalse(report.accepted)
        self.assertTrue(report.reverted)
        self.assertIn("test_sub (test_calc.TestCalc.test_sub)", report.comparison.new_failures)
        self.assertEqual(self.read_calc(), CALC)

    def test_safe_patch_is_accepted_and_kept(self):
        safe = CALC.replace("return a + b", "return a + b  # tweaked")
        patch = make_patch(self.project, self.tmp, safe)
        report = validate(project=self.project, patch=patch, framework="unittest", timeout=120)
        self.assertTrue(report.ok)
        self.assertTrue(report.accepted)
        self.assertFalse(report.reverted)
        self.assertEqual(self.read_calc(), safe)

    def test_keep_on_failure_leaves_changes(self):
        bad = CALC.replace("return a - b", "return a + b + 1")
        patch = make_patch(self.project, self.tmp, bad)
        report = validate(
            project=self.project, patch=patch, framework="unittest", timeout=120, keep_on_failure=True
        )
        self.assertFalse(report.ok)
        self.assertFalse(report.reverted)
        self.assertEqual(self.read_calc(), bad)

    def test_baseline_roundtrip(self):
        baseline_path = os.path.join(self.tmp, "baseline.json")
        report = validate(
            project=self.project,
            framework="unittest",
            timeout=120,
            save_baseline_path=baseline_path,
        )
        self.assertTrue(report.ok)
        self.assertTrue(os.path.exists(baseline_path))
        loaded = _load_baseline(baseline_path)
        self.assertEqual(set(loaded.results), set(report.baseline.results))
        bad = CALC.replace("return a + b", "return a - b")
        patch = make_patch(self.project, self.tmp, bad)
        report2 = validate(
            project=self.project,
            patch=patch,
            framework="unittest",
            timeout=120,
            baseline_path=baseline_path,
        )
        self.assertFalse(report2.ok)
        self.assertIn("test_add (test_calc.TestCalc.test_add)", report2.comparison.new_failures)
        self.assertTrue(report2.reverted)

    def test_no_patch_validates_current_tree(self):
        report = validate(project=self.project, framework="unittest", timeout=120)
        self.assertTrue(report.ok)
        self.assertTrue(report.accepted)

    def test_missing_project_errors(self):
        report = validate(project=os.path.join(self.tmp, "nope"), framework="unittest")
        self.assertFalse(report.ok)
        self.assertIn("not found", report.error)


if __name__ == "__main__":
    unittest.main()

import json
import os
import tempfile
import unittest

from ai_refactoring_validator.frameworks import (
    build_command,
    detect_framework,
    parse_cargo,
    parse_go,
    parse_jest_json,
    parse_pytest,
    parse_unittest,
)
from ai_refactoring_validator.models import Outcome

PYTEST_OUTPUT = """\
tests/test_calc.py::test_add PASSED [ 25%]
tests/test_calc.py::test_sub FAILED [ 50%]
tests/test_calc.py::test_mul SKIPPED [ 75%]
tests/test_calc.py::test_div ERROR [100%]
=========================== short test summary info ============================
FAILED tests/test_calc.py::test_sub - assert 1 == 2
ERROR tests/test_calc.py::test_div - ZeroDivisionError
==== 1 failed, 1 passed, 1 skipped, 1 error in 0.12s ====
"""

UNITTEST_OUTPUT = """\
test_add (test_calc.TestCalc) ... ok
test_sub (test_calc.TestCalc) ... FAIL
test_mul (test_calc.TestCalc) ... skipped 'not ready'
----------------------------------------------------------------------
Ran 3 tests in 0.001s

FAILED (failures=1, skipped=1)
"""

GO_OUTPUT = "\n".join(
    [
        json.dumps({"Action": "run", "Package": "example.com/m", "Test": "TestAdd"}),
        json.dumps({"Action": "output", "Package": "example.com/m", "Test": "TestAdd", "Output": "=== RUN TestAdd\n"}),
        json.dumps({"Action": "pass", "Package": "example.com/m", "Test": "TestAdd", "Elapsed": 0.01}),
        json.dumps({"Action": "run", "Package": "example.com/m", "Test": "TestSub"}),
        json.dumps({"Action": "fail", "Package": "example.com/m", "Test": "TestSub", "Elapsed": 0.02}),
        json.dumps({"Action": "pass", "Package": "example.com/m", "Elapsed": 0.03}),
    ]
)

CARGO_OUTPUT = """\
running 2 tests
test tests::test_add ... ok
test tests::test_sub ... FAILED

failures:

---- tests::test_sub stdout ----

test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out
"""


class TestParsers(unittest.TestCase):
    def test_parse_pytest(self):
        results = parse_pytest(PYTEST_OUTPUT)
        self.assertEqual(results["tests/test_calc.py::test_add"].outcome, Outcome.PASSED)
        self.assertEqual(results["tests/test_calc.py::test_sub"].outcome, Outcome.FAILED)
        self.assertEqual(results["tests/test_calc.py::test_mul"].outcome, Outcome.SKIPPED)
        self.assertEqual(results["tests/test_calc.py::test_div"].outcome, Outcome.ERROR)

    def test_parse_unittest(self):
        results = parse_unittest(UNITTEST_OUTPUT)
        self.assertEqual(results["test_add (test_calc.TestCalc)"].outcome, Outcome.PASSED)
        self.assertEqual(results["test_sub (test_calc.TestCalc)"].outcome, Outcome.FAILED)
        self.assertEqual(results["test_mul (test_calc.TestCalc)"].outcome, Outcome.SKIPPED)

    def test_parse_go(self):
        results = parse_go(GO_OUTPUT)
        self.assertEqual(results["example.com/m/TestAdd"].outcome, Outcome.PASSED)
        self.assertEqual(results["example.com/m/TestSub"].outcome, Outcome.FAILED)

    def test_parse_cargo(self):
        results = parse_cargo(CARGO_OUTPUT)
        self.assertEqual(results["tests::test_add"].outcome, Outcome.PASSED)
        self.assertEqual(results["tests::test_sub"].outcome, Outcome.FAILED)

    def test_parse_jest_json(self):
        payload = {
            "testResults": [
                {
                    "name": "/proj/src/calc.test.js",
                    "assertionResults": [
                        {"fullName": "adds numbers", "status": "passed"},
                        {"fullName": "subtracts numbers", "status": "failed", "failureMessages": ["Expected 1, received 2\n"]},
                        {"fullName": "pending case", "status": "pending"},
                    ],
                }
            ]
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump(payload, fh)
            path = fh.name
        try:
            results = parse_jest_json(path)
        finally:
            os.unlink(path)
        self.assertEqual(results["/proj/src/calc.test.js :: adds numbers"].outcome, Outcome.PASSED)
        failed = results["/proj/src/calc.test.js :: subtracts numbers"]
        self.assertEqual(failed.outcome, Outcome.FAILED)
        self.assertIn("Expected 1, received 2", failed.message)
        self.assertEqual(results["/proj/src/calc.test.js :: pending case"].outcome, Outcome.SKIPPED)


class TestDetectionAndCommands(unittest.TestCase):
    def test_detect_python_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "pyproject.toml"), "w").close()
            self.assertIn(detect_framework(tmp), ("pytest", "unittest"))

    def test_detect_go_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "go.mod"), "w").close()
            self.assertEqual(detect_framework(tmp), "go")

    def test_detect_node_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "package.json"), "w") as fh:
                json.dump({"devDependencies": {"jest": "^29.0.0"}}, fh)
            self.assertEqual(detect_framework(tmp), "jest")

    def test_detect_cargo_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            open(os.path.join(tmp, "Cargo.toml"), "w").close()
            self.assertEqual(detect_framework(tmp), "cargo")

    def test_custom_command_overrides(self):
        self.assertEqual(build_command("pytest", ".", test_command="pytest tests/ -q"), ["pytest", "tests/", "-q"])

    def test_builtin_commands(self):
        self.assertEqual(build_command("go", "."), ["go", "test", "-json", "./..."])
        self.assertEqual(build_command("cargo", "."), ["cargo", "test"])
        self.assertIn("-m", build_command("unittest", "."))

    def test_generic_requires_custom_command(self):
        with self.assertRaises(ValueError):
            build_command("generic", ".")


if __name__ == "__main__":
    unittest.main()

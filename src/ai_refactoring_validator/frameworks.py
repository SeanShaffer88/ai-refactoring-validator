import json
import os
import re
import shlex
import subprocess
import sys

from .models import Outcome, SuiteResult, TestResult

SUPPORTED_FRAMEWORKS = ("auto", "pytest", "unittest", "go", "jest", "cargo", "generic")


def detect_framework(project_dir):
    root = os.path.abspath(project_dir)
    names = set(os.listdir(root)) if os.path.isdir(root) else set()
    if "go.mod" in names:
        return "go"
    if "Cargo.toml" in names:
        return "cargo"
    if "package.json" in names:
        return "jest" if _package_json_depends_on(root, ("jest",)) else "generic"
    if names & {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "Pipfile", "poetry.lock"} or any(
        n.endswith(".py") for n in names
    ):
        return "pytest" if _pytest_available() else "unittest"
    return "generic"


def _package_json_depends_on(root, needles):
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return False
    deps = {}
    for key in ("dependencies", "devDependencies"):
        deps.update(data.get(key) or {})
    return any(n in deps for n in needles)


def _pytest_available():
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--version"],
            capture_output=True,
            timeout=30,
        )
        return proc.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def build_command(framework, project_dir, test_command=None, python=None, json_out=None):
    if test_command:
        return shlex.split(test_command)
    python = python or sys.executable
    if framework == "pytest":
        return [python, "-m", "pytest", "-v", "--tb=no", "-p", "no:cacheprovider"]
    if framework == "unittest":
        return [python, "-m", "unittest", "discover", "-v"]
    if framework == "go":
        return ["go", "test", "-json", "./..."]
    if framework == "jest":
        cmd = ["npx", "jest", "--silent", "--json"]
        if json_out:
            cmd += ["--outputFile", json_out]
        return cmd
    if framework == "cargo":
        return ["cargo", "test"]
    raise ValueError(
        f"No built-in test command for framework {framework!r}; pass --test-command."
    )


_PYTEST_LINE = re.compile(
    r"^(?P<node>\S+::\S+|\S+\.py)\s+(?P<status>PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b"
)
_PYTEST_SUMMARY = re.compile(
    r"=+\s*(?P<body>[0-9]+ failed.*?[0-9]+ passed.*?|.*?)\s+in\s+[0-9.]+s\s*=+"
)


def parse_pytest(output):
    results = {}
    for line in output.splitlines():
        m = _PYTEST_LINE.match(line.strip())
        if not m:
            continue
        status = m.group("status")
        outcome = {
            "PASSED": Outcome.PASSED,
            "FAILED": Outcome.FAILED,
            "ERROR": Outcome.ERROR,
            "SKIPPED": Outcome.SKIPPED,
            "XFAIL": Outcome.SKIPPED,
            "XPASS": Outcome.PASSED,
        }[status]
        results[m.group("node")] = TestResult(node_id=m.group("node"), outcome=outcome)
    return results


_UNITTEST_LINE = re.compile(r"^(?P<node>.+?)\s+\.\.\.\s+(?P<status>ok|FAIL|ERROR|skipped)\b")


def parse_unittest(output):
    results = {}
    for line in output.splitlines():
        m = _UNITTEST_LINE.match(line.strip())
        if not m:
            continue
        status = m.group("status")
        outcome = {
            "ok": Outcome.PASSED,
            "FAIL": Outcome.FAILED,
            "ERROR": Outcome.ERROR,
            "skipped": Outcome.SKIPPED,
        }[status]
        results[m.group("node")] = TestResult(node_id=m.group("node"), outcome=outcome)
    return results


def parse_go(output):
    results = {}
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        action = event.get("Action")
        test = event.get("Test")
        package = event.get("Package", "")
        if action in ("pass", "fail", "skip") and test:
            node = f"{package}/{test}" if package else test
            outcome = {"pass": Outcome.PASSED, "fail": Outcome.FAILED, "skip": Outcome.SKIPPED}[action]
            results[node] = TestResult(node_id=node, outcome=outcome)
    return results


_CARGO_LINE = re.compile(r"^test\s+(?P<node>\S+)\s+\.\.\.\s+(?P<status>ok|FAILED|ignored)\b")


def parse_cargo(output):
    results = {}
    for line in output.splitlines():
        m = _CARGO_LINE.match(line.strip())
        if not m:
            continue
        outcome = {"ok": Outcome.PASSED, "FAILED": Outcome.FAILED, "ignored": Outcome.SKIPPED}[m.group("status")]
        results[m.group("node")] = TestResult(node_id=m.group("node"), outcome=outcome)
    return results


def parse_jest_json(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    results = {}
    for suite in data.get("testResults", []):
        file_name = suite.get("name", "")
        for assertion in suite.get("assertionResults", []):
            status = assertion.get("status")
            outcome = {
                "passed": Outcome.PASSED,
                "failed": Outcome.FAILED,
                "pending": Outcome.SKIPPED,
                "skipped": Outcome.SKIPPED,
            }.get(status, Outcome.UNKNOWN)
            node = f"{file_name} :: {assertion.get('fullName', assertion.get('title', 'unknown'))}"
            message = ""
            failure = assertion.get("failureMessages") or []
            if failure:
                message = failure[0].splitlines()[0] if failure[0] else ""
            results[node] = TestResult(node_id=node, outcome=outcome, message=message)
    return results


PARSERS = {
    "pytest": parse_pytest,
    "unittest": parse_unittest,
    "go": parse_go,
    "cargo": parse_cargo,
}

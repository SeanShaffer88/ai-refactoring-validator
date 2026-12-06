import json
import os
from dataclasses import dataclass, field

from .differ import compare
from .frameworks import detect_framework
from .models import Outcome, SuiteResult, TestResult
from .runner import run_suite
from .snapshot import FileBackup, apply_patch, parse_patch_files


@dataclass
class ValidationReport:
    project: str
    framework: str
    patch: str = ""
    baseline: SuiteResult = None
    validation: SuiteResult = None
    comparison: object = None
    accepted: bool = False
    reverted: bool = False
    error: str = ""
    details: dict = field(default_factory=dict)

    @property
    def ok(self):
        return not self.error and self.comparison is not None and not self.comparison.regressed


def _load_baseline(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    results = {
        node: TestResult(node_id=item["node_id"], outcome=Outcome(item["outcome"]), message=item.get("message", ""))
        for node, item in data.get("results", {}).items()
    }
    return SuiteResult(
        framework=data.get("framework", "unknown"),
        command=data.get("command", []),
        exit_code=data.get("exit_code", 0),
        duration=data.get("duration", 0.0),
        results=results,
    )


def save_baseline(suite, path):
    payload = {
        "framework": suite.framework,
        "command": suite.command,
        "exit_code": suite.exit_code,
        "duration": suite.duration,
        "results": {
            node: {"node_id": r.node_id, "outcome": r.outcome.value, "message": r.message}
            for node, r in suite.results.items()
        },
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)


def validate(
    project=".",
    patch=None,
    test_command=None,
    framework="auto",
    python=None,
    timeout=600,
    baseline_path=None,
    save_baseline_path=None,
    keep_on_failure=False,
):
    project = os.path.abspath(project)
    if not os.path.isdir(project):
        return ValidationReport(project=project, framework=framework, error=f"project directory not found: {project}")
    if framework == "auto":
        framework = detect_framework(project)

    report = ValidationReport(project=project, framework=framework, patch=os.path.abspath(patch) if patch else "")

    if baseline_path:
        try:
            baseline = _load_baseline(baseline_path)
        except (OSError, ValueError, KeyError) as exc:
            report.error = f"could not load baseline from {baseline_path}: {exc}"
            return report
    else:
        baseline = run_suite(project, framework, test_command=test_command, python=python, timeout=timeout)
        if save_baseline_path:
            save_baseline(baseline, save_baseline_path)
    report.baseline = baseline
    if baseline.timed_out or baseline.error:
        report.error = f"baseline run failed: {baseline.error or 'exit code %d' % baseline.exit_code}"
        report.details["baseline_raw_output"] = baseline.raw_output[-4000:]
        return report

    backup = None
    if patch:
        try:
            with open(patch, encoding="utf-8") as fh:
                patch_text = fh.read()
            affected = parse_patch_files(patch_text)
            backup = FileBackup(project)
            backup.backup(affected)
            apply_patch(project, patch)
        except (OSError, RuntimeError) as exc:
            report.error = f"could not apply patch: {exc}"
            if backup is not None:
                backup.restore()
                report.reverted = True
            return report

    validation = run_suite(project, framework, test_command=test_command, python=python, timeout=timeout)
    report.validation = validation
    report.comparison = compare(baseline, validation)

    if report.comparison.regressed:
        report.accepted = False
        if backup is not None and not keep_on_failure:
            backup.restore()
            report.reverted = True
    else:
        report.accepted = True
    return report

import json
from dataclasses import asdict


def _suite_to_dict(suite):
    if suite is None:
        return None
    return {
        "framework": suite.framework,
        "command": suite.command,
        "exit_code": suite.exit_code,
        "duration": suite.duration,
        "timed_out": suite.timed_out,
        "error": suite.error,
        "counts": {
            "total": suite.total,
            "passed": suite.passed,
            "failed": suite.failed,
            "errors": suite.errors,
            "skipped": suite.skipped,
        },
        "results": {
            node: {"node_id": r.node_id, "outcome": r.outcome.value, "message": r.message}
            for node, r in suite.results.items()
        },
    }


def _comparison_to_dict(comp):
    if comp is None:
        return None
    return {
        "regressed": comp.regressed,
        "new_failure_count": comp.new_failure_count,
        "new_failures": {n: {"outcome": r.outcome.value, "message": r.message} for n, r in comp.new_failures.items()},
        "new_passes": sorted(comp.new_passes),
        "still_failing": sorted(comp.still_failing),
        "disappeared": comp.disappeared,
    }


def report_to_dict(report):
    return {
        "project": report.project,
        "framework": report.framework,
        "patch": report.patch,
        "accepted": report.accepted,
        "reverted": report.reverted,
        "ok": report.ok,
        "error": report.error,
        "baseline": _suite_to_dict(report.baseline),
        "validation": _suite_to_dict(report.validation),
        "comparison": _comparison_to_dict(report.comparison),
    }


def render_json(report):
    return json.dumps(report_to_dict(report), indent=2)


def render_text(report):
    lines = []
    lines.append(f"AI Refactoring Validator — project: {report.project}")
    lines.append(f"Framework: {report.framework}" + (f"  Patch: {report.patch}" if report.patch else "  (no patch; validating current tree)"))
    if report.error:
        lines.append(f"ERROR: {report.error}")
        return "\n".join(lines)
    base, val = report.baseline, report.validation
    if base:
        lines.append(
            f"Baseline:   {base.passed} passed, {base.failed} failed, {base.errors} errors, "
            f"{base.skipped} skipped ({base.total} total) in {base.duration}s"
        )
    if val:
        status = "TIMED OUT" if val.timed_out else f"exit code {val.exit_code}"
        lines.append(
            f"Validation: {val.passed} passed, {val.failed} failed, {val.errors} errors, "
            f"{val.skipped} skipped ({val.total} total) in {val.duration}s [{status}]"
        )
    comp = report.comparison
    if comp:
        lines.append("")
        if comp.regressed:
            lines.append(f"REGRESSION: {comp.new_failure_count} test(s) newly failing:")
            for node, r in sorted(comp.new_failures.items()):
                lines.append(f"  - {node} [{r.outcome.value}]")
                if r.message:
                    lines.append(f"      {r.message}")
        else:
            lines.append("No new test failures introduced by the change.")
        if comp.new_passes:
            lines.append(f"Newly passing: {len(comp.new_passes)} test(s):")
            for node in sorted(comp.new_passes):
                lines.append(f"  + {node}")
        if comp.still_failing:
            lines.append(f"Pre-existing failures (not caused by this change): {len(comp.still_failing)}")
        if comp.disappeared:
            lines.append(f"Tests missing from validation run: {len(comp.disappeared)}")
    lines.append("")
    if report.accepted:
        lines.append("RESULT: ACCEPTED — changes kept.")
    elif report.reverted:
        lines.append("RESULT: REJECTED — changes reverted automatically.")
    else:
        lines.append("RESULT: REJECTED — review failures (changes left in place; use --keep-on-failure semantics via patch mode to auto-revert).")
    return "\n".join(lines)

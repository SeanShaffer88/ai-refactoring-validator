import argparse
import sys

from .frameworks import SUPPORTED_FRAMEWORKS
from .report import render_json, render_text
from .validator import validate

EXIT_OK = 0
EXIT_REJECTED = 1
EXIT_ERROR = 2


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ai-refactoring-validator",
        description=(
            "Cross-check AI-generated code edits against the project's existing unit "
            "test suite before accepting changes. Runs the suite on the pre-edit tree, "
            "applies the edit, runs it again, and reports/reverts regressions."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)
    val = sub.add_parser("validate", help="Validate an AI-generated patch (or the current tree) against the test suite.")
    val.add_argument("--project", default=".", help="Project directory (default: current directory).")
    val.add_argument("--patch", default=None, help="Unified diff file with the AI-generated edit. When omitted, the current working tree is validated as-is (no auto-revert possible).")
    val.add_argument("--framework", default="auto", choices=SUPPORTED_FRAMEWORKS, help="Test framework to use (default: auto-detect).")
    val.add_argument("--test-command", default=None, help="Custom test command, e.g. 'python -m pytest tests/'. Overrides framework detection.")
    val.add_argument("--python", default=None, help="Python interpreter used for pytest/unittest runs (default: the running interpreter).")
    val.add_argument("--timeout", type=int, default=600, help="Per test-suite run timeout in seconds (default: 600).")
    val.add_argument("--baseline", default=None, help="JSON file with a previously recorded baseline suite result to compare against.")
    val.add_argument("--save-baseline", default=None, help="Write the baseline suite result to this JSON file for reuse.")
    val.add_argument("--keep-on-failure", action="store_true", help="Do not revert the patch when regressions are detected.")
    val.add_argument("--json", action="store_true", help="Emit a machine-readable JSON report.")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "validate":
        report = validate(
            project=args.project,
            patch=args.patch,
            test_command=args.test_command,
            framework=args.framework,
            python=args.python,
            timeout=args.timeout,
            baseline_path=args.baseline,
            save_baseline_path=args.save_baseline,
            keep_on_failure=args.keep_on_failure,
        )
        print(render_json(report) if args.json else render_text(report))
        if report.error:
            return EXIT_ERROR
        return EXIT_OK if report.ok else EXIT_REJECTED
    return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())

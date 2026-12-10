# ai-refactoring-validator

Run your existing tests before and after an AI-written change, and see what failed.

**On this page:** [Start here](#start-here) · [Guide](#help-and-reference)

## Start here

[![CI](https://github.com/SeanShaffer88/ai-refactoring-validator/actions/workflows/ci.yml/badge.svg)](https://github.com/SeanShaffer88/ai-refactoring-validator/actions/workflows/ci.yml)

Compares your project’s test results before and after an AI-written change. It can undo a change that introduces failures. A passing result is not a code review.

The validator runs your test suite on the pre-edit tree (baseline), applies the AI-generated patch, runs the suite again, and compares the results. If the edit introduces **new** test failures, the change is rejected and automatically reverted. Pre-existing failures are reported separately and never block acceptance.

## Install

```bash
pip install .
```

or run without installing:

```bash
python -m ai_refactoring_validator validate --project /path/to/project --patch edit.diff
```

Requires Python >= 3.9. No third-party dependencies.

## Help and reference

<details>
<summary>Usage and troubleshooting</summary>

## How it works

1. **Baseline run** — executes the project's unit tests on the current (pre-edit) tree.
2. **Apply** — applies the AI-generated unified diff (`git apply`, falling back to `patch -p1`) after backing up every file the diff touches.
3. **Validation run** — executes the test suite again on the edited tree.
4. **Compare** — flags any test that newly fails or errors. Tests that were already failing are ignored.
5. **Decide** — on regression the patch is reverted from the backup (unless `--keep-on-failure`); otherwise the change is kept.

Exit codes: `0` = accepted, `1` = rejected (regressions), `2` = tool/setup error.

## Usage

```bash
# Validate an AI-generated patch against the project's test suite
ai-refactoring-validator validate --project . --patch ai-edit.diff

# Machine-readable report for CI
ai-refactoring-validator validate --project . --patch ai-edit.diff --json

# Cache the baseline (e.g. from a green main branch) and reuse it later
ai-refactoring-validator validate --project . --save-baseline baseline.json
ai-refactoring-validator validate --project . --patch ai-edit.diff --baseline baseline.json

# Override framework detection or supply a custom test command
ai-refactoring-validator validate --project . --patch ai-edit.diff --framework pytest
ai-refactoring-validator validate --project . --patch ai-edit.diff --test-command "python -m pytest tests/ -q"
```

### Options

| Option | Description |
| --- | --- |
| `--project DIR` | Project directory (default: current directory). |
| `--patch FILE` | Unified diff with the AI-generated edit. Without it, the current tree is validated as-is (no auto-revert). |
| `--framework` | `auto` (default), `pytest`, `unittest`, `go`, `jest`, `cargo`, or `generic`. |
| `--test-command CMD` | Custom test command; overrides framework detection. |
| `--python PATH` | Interpreter used for pytest/unittest runs. |
| `--timeout SECONDS` | Per-run timeout (default: 600). |
| `--baseline FILE` | JSON baseline from a previous run to compare against. |
| `--save-baseline FILE` | Save the baseline result as JSON. |
| `--keep-on-failure` | Report regressions but leave the changes in place. |
| `--json` | Emit a JSON report instead of text. |

## Supported frameworks

Auto-detected from project files; output is parsed into per-test results:

- **pytest** / **unittest** — Python projects
- **go test -json** — Go modules
- **jest --json** — Node projects with jest
- **cargo test** — Rust crates
- **generic** — any custom `--test-command` (aggregate pass/fail via exit code)

## License

MIT

</details>

<details>
<summary>Build, tests and automation</summary>

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

</details>

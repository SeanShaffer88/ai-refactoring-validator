# Roadmap

## Available now

The validator compares test results before and after a patch. It reports failures that already existed separately from newly failed tests. It can also restore the files the patch changed.

## Next priorities

- Test restore on a copy of a project with existing edits and with files added, renamed, or removed by the patch. These checks should confirm the original work is preserved.
- Report test timeouts, missing results, and stale saved baselines as inconclusive instead of treating them as a pass.
- Add a small before-and-after example that shows a passing patch, a rejected patch, and what the report can and cannot prove.

See the [usage guide](README.md) and [end-to-end tests](tests/test_validator_e2e.py).

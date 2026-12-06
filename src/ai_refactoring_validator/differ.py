from dataclasses import dataclass, field

from .models import FAILING, Outcome, SuiteResult


@dataclass
class Comparison:
    baseline: SuiteResult
    validation: SuiteResult
    new_failures: dict = field(default_factory=dict)
    new_passes: dict = field(default_factory=dict)
    still_failing: dict = field(default_factory=dict)
    disappeared: list = field(default_factory=list)

    @property
    def regressed(self):
        return bool(self.new_failures)

    @property
    def new_failure_count(self):
        return len(self.new_failures)


def compare(baseline, validation):
    new_failures = {}
    new_passes = {}
    still_failing = {}
    for node, result in validation.results.items():
        base = baseline.results.get(node)
        if result.outcome in FAILING:
            if base is None or base.outcome not in FAILING:
                new_failures[node] = result
            else:
                still_failing[node] = result
        elif result.outcome == Outcome.PASSED and base is not None and base.outcome in FAILING:
            new_passes[node] = result
    disappeared = [node for node in baseline.results if node not in validation.results]
    return Comparison(
        baseline=baseline,
        validation=validation,
        new_failures=new_failures,
        new_passes=new_passes,
        still_failing=still_failing,
        disappeared=disappeared,
    )

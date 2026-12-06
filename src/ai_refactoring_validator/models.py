from dataclasses import dataclass, field
from enum import Enum


class Outcome(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"
    UNKNOWN = "unknown"


FAILING = (Outcome.FAILED, Outcome.ERROR)


@dataclass
class TestResult:
    node_id: str
    outcome: Outcome
    message: str = ""


@dataclass
class SuiteResult:
    framework: str
    command: list
    exit_code: int
    duration: float
    results: dict = field(default_factory=dict)
    raw_output: str = ""
    timed_out: bool = False
    error: str = ""

    @property
    def passed(self):
        return sum(1 for r in self.results.values() if r.outcome == Outcome.PASSED)

    @property
    def failed(self):
        return sum(1 for r in self.results.values() if r.outcome == Outcome.FAILED)

    @property
    def errors(self):
        return sum(1 for r in self.results.values() if r.outcome == Outcome.ERROR)

    @property
    def skipped(self):
        return sum(1 for r in self.results.values() if r.outcome == Outcome.SKIPPED)

    @property
    def total(self):
        return len(self.results)

    @property
    def ok(self):
        return not self.timed_out and not self.error and self.exit_code == 0 and self.failed == 0 and self.errors == 0

    def failing(self):
        return {k: v for k, v in self.results.items() if v.outcome in FAILING}

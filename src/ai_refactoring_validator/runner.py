import os
import shutil
import subprocess
import tempfile
import time

from .frameworks import PARSERS, build_command, parse_jest_json
from .models import SuiteResult


def run_suite(project_dir, framework, test_command=None, python=None, timeout=600):
    project_dir = os.path.abspath(project_dir)
    command = build_command(framework, project_dir, test_command=test_command, python=python)
    json_out = None
    if framework == "jest" and not test_command:
        handle = tempfile.NamedTemporaryFile(prefix="jest-results-", suffix=".json", delete=False)
        json_out = handle.name
        handle.close()
        command = build_command(framework, project_dir, json_out=json_out)
    env = os.environ.copy()
    pycache = tempfile.mkdtemp(prefix="ai-refactoring-validator-pycache-")
    env["PYTHONPYCACHEPREFIX"] = pycache
    started = time.monotonic()
    try:
        proc = subprocess.run(
            command,
            cwd=project_dir,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
        )
        duration = time.monotonic() - started
        output = (proc.stdout or "") + (proc.stderr or "")
        exit_code = proc.returncode
        timed_out = False
    except subprocess.TimeoutExpired as exc:
        duration = time.monotonic() - started
        output = ((exc.stdout or b"").decode("utf-8", "replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")) + (
            (exc.stderr or b"").decode("utf-8", "replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        )
        exit_code = -1
        timed_out = True
    except OSError as exc:
        duration = time.monotonic() - started
        shutil.rmtree(pycache, ignore_errors=True)
        return SuiteResult(
            framework=framework,
            command=command,
            exit_code=-1,
            duration=duration,
            raw_output="",
            error=f"failed to start test command: {exc}",
        )

    results = {}
    error = ""
    if timed_out:
        error = f"test suite timed out after {timeout}s"
    elif framework in PARSERS:
        results = PARSERS[framework](output)
    elif framework == "jest" and json_out:
        try:
            results = parse_jest_json(json_out)
        except (OSError, ValueError) as exc:
            error = f"failed to parse jest JSON output: {exc}"
    if json_out:
        try:
            os.unlink(json_out)
        except OSError:
            pass
    shutil.rmtree(pycache, ignore_errors=True)
    return SuiteResult(
        framework=framework if not test_command else "custom",
        command=command,
        exit_code=exit_code,
        duration=round(duration, 3),
        results=results,
        raw_output=output,
        timed_out=timed_out,
        error=error,
    )

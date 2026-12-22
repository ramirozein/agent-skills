"""Collect independent observations from the project's reviewed local test adapter."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid


MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
TIMEOUT_SECONDS = 30


def _run(script: Path, request: bytes, issues: list[str]) -> bytes:
    # A seekable stdin lets the adapter read and write in either order.
    with tempfile.TemporaryFile() as batch:
        batch.write(request)
        batch.seek(0)
        child = subprocess.Popen(
            [sys.executable, "-I", "-S", script],
            cwd=script.parents[2], env={}, start_new_session=os.name == "posix",
            stdin=batch, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )

    output = bytearray()

    def read_output():
        try:
            with child.stdout as stream:
                while len(output) <= MAX_OUTPUT_BYTES:
                    chunk = stream.read1(min(65536, MAX_OUTPUT_BYTES + 1 - len(output)))
                    if not chunk:
                        return
                    output.extend(chunk)
        except OSError:
            issues.append("Unable to read adapter output.")

    # Bound both the process and its pipe, including a pipe held open by a child.
    deadline = time.monotonic() + TIMEOUT_SECONDS
    reader = threading.Thread(target=read_output, daemon=True)
    reader.start()
    reader.join(TIMEOUT_SECONDS)
    if len(output) > MAX_OUTPUT_BYTES:
        issues.append("Adapter output exceeds the byte limit.")
    elif reader.is_alive():
        issues.append("Adapter output timed out.")
    else:
        try:
            if child.wait(timeout=max(0, deadline - time.monotonic())):
                issues.append("Adapter exited unsuccessfully.")
            return bytes(output)
        except subprocess.TimeoutExpired:
            issues.append("Adapter timed out.")

    try:
        if os.name == "posix":
            os.killpg(child.pid, signal.SIGKILL)
        else:
            child.kill()
    except ProcessLookupError:
        pass
    child.wait(timeout=1)
    reader.join(1)
    # Only complete lines are evidence when the transport was interrupted.
    return bytes(output[:MAX_OUTPUT_BYTES]).rpartition(b"\n")[0]


def _invalid_number(value):
    raise ValueError("Non-JSON number.")


def _responses(data: bytes, run: str, expected: dict, issues: list[str]) -> dict:
    seen = set()
    observations = {}
    invalid = duplicates = 0

    def decode_object(pairs):
        nonlocal ambiguous
        obj = dict(pairs)
        if len(obj) != len(pairs):
            ambiguous = True
        return obj

    for line in data.splitlines():
        ambiguous = False
        try:
            row = json.loads(line.decode("utf-8"), object_pairs_hook=decode_object,
                             parse_constant=_invalid_number)
        except (ValueError, RecursionError):
            invalid += 1
            continue
        key = row.get("id") if isinstance(row, dict) else None
        if not isinstance(key, str) or key not in expected:
            invalid += 1
            continue
        if key in seen:
            observations.pop(key, None)
            duplicates += 1
            continue
        seen.add(key)
        if (ambiguous or row.keys() != {"run", "id", "entity", "steps"}
                or row["run"] != run or row["entity"] != expected[key]
                or not isinstance(row["steps"], list)):
            invalid += 1
            continue
        observations[key] = row

    if invalid:
        issues.append(f"Invalid or mismatched adapter responses: {invalid}.")
    if duplicates:
        issues.append(f"Duplicate adapter responses: {duplicates}.")
    if len(observations) != len(expected):
        issues.append(f"Cases without usable observations: {len(expected) - len(observations)}.")
    return observations


def collect(root: Path, cases: list[dict]) -> tuple[str, dict[str, dict], list[str]]:
    """Run one fixed adapter and retain independently attributable observations."""
    run = uuid.uuid4().hex
    if not cases:
        return run, {}, ["No cases to run."]
    expected = {case["id"]: case["entity"] for case in cases}
    if len(expected) != len(cases):
        return run, {}, ["Case identifiers must be unique."]

    root = root.absolute()
    script = root / "adapters" / "run.py"
    if root.is_symlink() or script.parent.is_symlink() or script.is_symlink() or not script.is_file():
        return run, {}, ["Expected a regular local adapters/run.py without symlinks."]
    request = json.dumps({"run": run, "cases": cases}, separators=(",", ":"), allow_nan=False).encode()
    if len(request) > MAX_INPUT_BYTES:
        return run, {}, ["Adapter request exceeds the byte limit."]

    issues = []
    try:
        data = _run(script, request, issues)
    except (OSError, subprocess.SubprocessError):
        return run, {}, ["Could not run the local adapter."]
    return run, _responses(data, run, expected, issues), issues

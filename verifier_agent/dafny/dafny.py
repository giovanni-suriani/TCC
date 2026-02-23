from __future__ import annotations

import fcntl
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from verifier_agent.dafny._base import DafnyError, DafnyOutputBase
from verifier_agent.utils import print_separator

if TYPE_CHECKING:
    import sys

    if sys.version_info >= (3, 11):
        from typing import Self
    else:
        from typing_extensions import Self


# Dafny text output format: file.dfy(line,col): Severity: message
_DIAG_RE = re.compile(
    r"^.*?\((\d+),(\d+)\):\s*(Error|Warning|Info):\s*(.+)$", re.MULTILINE
)


@dataclass
class _Message:
    line: int
    column: int
    severity: str
    message: str


def _parse_text_output(output: str) -> list[_Message]:
    messages = []
    for m in _DIAG_RE.finditer(output):
        messages.append(
            _Message(
                line=int(m.group(1)),
                column=int(m.group(2)),
                severity=m.group(3),
                message=m.group(4).strip(),
            )
        )
    return messages


def _parse_json_output(output: str) -> list[_Message]:
    """Fallback: attempt to parse Dafny JSON output format."""
    try:
        data = json.loads(output)
        diagnostics = data if isinstance(data, list) else data.get("diagnostics", [])
        messages = []
        for d in diagnostics:
            sev_raw = d.get("severity", 99)
            if isinstance(sev_raw, str):
                severity = sev_raw
            else:
                severity = {0: "Error", 1: "Warning"}.get(sev_raw, "Info")
            start = d.get("start", d)
            messages.append(
                _Message(
                    line=start.get("line", 0),
                    column=start.get("character", 0),
                    severity=severity,
                    message=d.get("message", ""),
                )
            )
        return messages
    except (json.JSONDecodeError, AttributeError, TypeError):
        return []


class DafnyOutput(DafnyOutputBase):
    def __init__(self, raw: str, code: str) -> None:
        super().__init__(raw, code)
        self._messages = _parse_text_output(raw) or _parse_json_output(raw)
        # If output explicitly says verification successful, treat as verified
        self._explicit_success = (
            "verified successfully" in raw.lower()
            or "0 errors" in raw.lower()
            or raw.strip() == ""
        )

    @property
    def _error_messages(self) -> list[_Message]:
        if self._explicit_success and not any(
            m.severity == "Error" for m in self._messages
        ):
            return []
        return [m for m in self._messages if m.severity == "Error"]

    def errors(self, max_error_lines: int | None = None) -> list[DafnyError]:
        return [
            DafnyError(
                line=m.line,
                column=m.column,
                message=(
                    "\n".join(m.message.splitlines()[:max_error_lines])
                    if max_error_lines
                    else m.message
                ),
            )
            for m in self._error_messages
        ]

    @classmethod
    def load_if_exists(cls, path: Path | str, code: str) -> Self | None:
        path = Path(path)
        if path.exists():
            return cls(path.read_text(encoding="utf-8"), code)
        return None

    def save(self, path: Path | str) -> None:
        Path(path).write_text(self._raw, encoding="utf-8")


def verify_program(
    workspace: Path | str,
    code: str,
    max_attempts: int = 3,
) -> DafnyOutput | None:
    print(f"Verifying Dafny program:\n{code}")
    print_separator()
    target_path = Path(workspace) / "Target.dfy"
    lock_path = target_path.with_suffix(".dfy.lock")

    try:
        with open(lock_path, "a+") as lf:
            fcntl.flock(lf, fcntl.LOCK_EX)
            try:
                target_path.write_text(code, encoding="utf-8")
                res = subprocess.run(
                    ["dafny", "verify", str(target_path)],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                raw_output = res.stdout + res.stderr
                output = DafnyOutput(raw_output, code)
                print("Dafny output:")
                print(output)
                print_separator()
                return output
            finally:
                fcntl.flock(lf, fcntl.LOCK_UN)
    except Exception as e:
        print(f"Error during Dafny verification: {e}")
        if max_attempts > 0:
            print(f"Retrying verification (remaining attempts: {max_attempts})...")
            return verify_program(workspace, code, max_attempts - 1)
        print("Max attempts reached. Verification failed.")
        return None

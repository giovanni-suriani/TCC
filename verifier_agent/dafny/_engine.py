from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Literal

from verifier_agent.dafny.dafny import DafnyOutput
from verifier_agent.dafny.dafny import verify_program as _verify_program

if TYPE_CHECKING:
    from verifier_agent.dafny._base import DafnyOutputBase

VerifierType = Literal["dafny"]


def verify_program(
    workspace: Path | str,
    code: str,
    max_attempts: int = 3,
    *,
    method: VerifierType | None = None,
) -> DafnyOutputBase | None:
    return _verify_program(workspace, code, max_attempts)


def maybe_load_prev_output(
    resume_from: Path | str | None,
    log_file: str | Path,
    code: str,
    *,
    method: VerifierType | None = None,
) -> DafnyOutputBase | None:
    if not resume_from:
        return None
    return DafnyOutput.load_if_exists(Path(resume_from) / log_file, code)

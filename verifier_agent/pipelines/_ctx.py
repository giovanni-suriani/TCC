from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from verifier_agent.runner._base import BaseRunner

if TYPE_CHECKING:
    import sys
    from typing import Any

    from verifier_agent._config import Config

    if sys.version_info >= (3, 11):
        from typing import Self
    else:
        from typing_extensions import Self


@dataclass
class VerificationContext:
    cfg: Config
    program: str                       # Dafny method signature + spec (no body)
    log_dir: Path | str
    workspace: Path | str
    runner: BaseRunner
    resume_from: Path | str | None = field(default=None)
    results: dict[str, Any] = field(default_factory=dict)
    dafny_header: str = field(init=False)

    def __post_init__(self) -> None:
        self.dafny_header = getattr(self.cfg, "dafny_header", "")

    def with_new_lemma(self, lemma_signature: str) -> Self:
        """Create a child context to prove an auxiliary lemma."""
        return type(self)(
            cfg=self.cfg,
            program=lemma_signature,
            log_dir=self.log_dir,
            workspace=self.workspace,
            runner=self.runner,
            resume_from=self.resume_from,
            results=self.results,
        )


@dataclass
class LogSession:
    prefix: str | None = field(default=None)
    suffix: str | None = field(default=None)
    sub_dir: Path | str = field(default=Path(""))

    def get_log_filename(self, base_name: str) -> Path:
        name = base_name
        if self.prefix:
            name = f"{self.prefix}{name}"
        if self.suffix:
            name = name.replace(".", f"{self.suffix}.")
        return Path(self.sub_dir) / name

    def with_prefix(self, prefix: str) -> Self:
        return type(self)(prefix=prefix, suffix=self.suffix, sub_dir=self.sub_dir)

    def with_suffix(self, suffix: str) -> Self:
        return type(self)(prefix=self.prefix, suffix=suffix, sub_dir=self.sub_dir)

    def with_sub_dir(self, sub_dir: Path | str) -> Self:
        return type(self)(prefix=self.prefix, suffix=self.suffix, sub_dir=sub_dir)

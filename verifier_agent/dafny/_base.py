from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    import sys
    from pathlib import Path
    from typing import Any

    if sys.version_info >= (3, 11):
        from typing import Self
    else:
        from typing_extensions import Self


@dataclass
class DafnyError:
    line: int
    column: int
    message: str


class DafnyOutputBase(ABC):
    def __init__(self, raw: Any, code: str) -> None:
        self._raw = raw
        self._code = code

    @property
    @abstractmethod
    def _error_messages(self) -> list[Any]:
        pass

    def is_verified(self) -> bool:
        return not self._error_messages

    @property
    def num_errors(self) -> int:
        return len(self._error_messages)

    @abstractmethod
    def errors(self, max_error_lines: int | None = None) -> list[DafnyError]:
        pass

    @classmethod
    @abstractmethod
    def load_if_exists(cls, path: Path | str, code: str) -> Self | None:
        pass

    @abstractmethod
    def save(self, path: Path | str) -> None:
        pass

    def __str__(self) -> str:
        return str(self._raw)


class VerifyProgramProtocol(Protocol):
    def __call__(
        self,
        workspace: Path | str,
        code: str,
        max_attempts: int = 3,
    ) -> DafnyOutputBase | None: ...

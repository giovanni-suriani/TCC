from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from types import ModuleType, SimpleNamespace
from typing import TYPE_CHECKING, Literal, TypeAlias

from verifier_agent._prompts import (
    prepare_output_prefix,
    prepare_prompt,
    prepare_required_contents,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any

Config: TypeAlias = SimpleNamespace | ModuleType


@dataclass
class TaskConfig:
    model: str
    filename: str
    prompt: str
    runner_type: str = field(default="openai_api")
    max_tokens: int | None = field(default=None)
    required_contents: list[str] | None = field(default=None)
    messages: Callable[[str], list[dict[str, str]]] | None = field(default=None)
    extract_output_format: Literal["code", "text", "all"] = field(default="code")
    output_start_marker: str | None = field(default=None)
    max_attempts: int = field(default=3)
    output_prefix: str | None = field(default=None)
    forbidden_strings: list[str] | None = field(default=None)

    def prepare_prompt(self, **kwargs: Any) -> str:
        return prepare_prompt(self, **kwargs)

    def prepare_required_contents(self, **kwargs: Any) -> list[str] | None:
        return prepare_required_contents(self, **kwargs)

    def prepare_output_prefix(self, **kwargs: Any) -> str | None:
        return prepare_output_prefix(self, **kwargs)


def load_config(config_name: str, additional_name: str | None = None) -> Config:
    cfg = importlib.import_module(f"configs.{config_name}")
    cfg.config_name = config_name + (additional_name or "")  # type: ignore
    return cfg

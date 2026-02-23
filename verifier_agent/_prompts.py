from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any

    from verifier_agent._config import TaskConfig


def prepare_prompt(task_cfg: TaskConfig, **kwargs: Any) -> str:
    return task_cfg.prompt.format(**kwargs)


def prepare_required_contents(
    task_cfg: TaskConfig, **kwargs: Any
) -> list[str] | None:
    return (
        [template.format(**kwargs) for template in task_cfg.required_contents]
        if task_cfg.required_contents
        else None
    )


def prepare_output_prefix(task_cfg: TaskConfig, **kwargs: Any) -> str | None:
    return task_cfg.output_prefix and task_cfg.output_prefix.format(**kwargs)

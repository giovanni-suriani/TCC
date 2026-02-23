from __future__ import annotations

import os
from typing import TYPE_CHECKING

from openai import APITimeoutError, OpenAI

from verifier_agent.runner._base import BaseRunner
from verifier_agent.runner._register import register_runner

if TYPE_CHECKING:
    from verifier_agent._config import TaskConfig


@register_runner("openai_api")
class OpenAIApiRunner(BaseRunner):
    def __init__(self, api_key: str | None = None, **kwargs: object) -> None:
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self._clients: dict[str, OpenAI] = {}

    def _prepare_lazy(self, task_cfg: TaskConfig) -> None:
        if task_cfg.model not in self._clients:
            self._clients[task_cfg.model] = OpenAI(api_key=self._api_key)

    def _generate_output(
        self,
        task_cfg: TaskConfig,
        prompt: str,
    ) -> str | None:
        assert task_cfg.messages is not None, (
            "messages callable must be provided for OpenAIApiRunner"
        )
        try:
            completion = self._clients[task_cfg.model].chat.completions.create(
                model=task_cfg.model,
                messages=task_cfg.messages(prompt),  # type: ignore
                max_tokens=task_cfg.max_tokens,
            )
            return completion.choices[0].message.content
        except APITimeoutError as e:
            print(f"OpenAI API call timed out: {e}. Retrying...")
            return None
        except Exception as e:
            print(f"OpenAI API call failed: {e}. Retrying...")
            return None

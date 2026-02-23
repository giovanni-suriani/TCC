from __future__ import annotations

import os
from typing import TYPE_CHECKING

from verifier_agent.runner._base import BaseRunner
from verifier_agent.runner._register import register_runner

if TYPE_CHECKING:
    from verifier_agent._config import TaskConfig


@register_runner("claude_api")
class ClaudeApiRunner(BaseRunner):
    def __init__(self, api_key: str | None = None, **kwargs: object) -> None:
        import anthropic

        self._client = anthropic.Anthropic(
            api_key=api_key or os.environ.get("ANTHROPIC_API_KEY")
        )

    def _generate_output(
        self,
        task_cfg: TaskConfig,
        prompt: str,
    ) -> str | None:
        assert task_cfg.messages is not None, (
            "messages callable must be provided for ClaudeApiRunner"
        )
        try:
            raw_messages = task_cfg.messages(prompt)

            # Anthropic API: system prompt is a separate parameter
            system: str | None = None
            chat_messages = []
            for msg in raw_messages:
                if msg["role"] == "system":
                    system = msg["content"]
                else:
                    chat_messages.append(msg)

            kwargs: dict = {
                "model": task_cfg.model,
                "max_tokens": task_cfg.max_tokens or 4096,
                "messages": chat_messages,
            }
            if system:
                kwargs["system"] = system

            response = self._client.messages.create(**kwargs)
            return response.content[0].text
        except Exception as e:
            print(f"Claude API call failed: {e}. Retrying...")
            return None

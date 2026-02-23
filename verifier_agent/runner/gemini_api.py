from __future__ import annotations

import os
from typing import TYPE_CHECKING

from verifier_agent.runner._base import BaseRunner
from verifier_agent.runner._register import register_runner

if TYPE_CHECKING:
    from verifier_agent._config import TaskConfig


@register_runner("gemini_api")
class GeminiApiRunner(BaseRunner):
    def __init__(self, api_key: str | None = None, **kwargs: object) -> None:
        import google.generativeai as genai

        genai.configure(api_key=api_key or os.environ.get("GOOGLE_API_KEY"))
        self._genai = genai
        self._models: dict[str, object] = {}

    def _prepare_lazy(self, task_cfg: TaskConfig) -> None:
        if task_cfg.model not in self._models:
            self._models[task_cfg.model] = self._genai.GenerativeModel(task_cfg.model)

    def _generate_output(
        self,
        task_cfg: TaskConfig,
        prompt: str,
    ) -> str | None:
        assert task_cfg.messages is not None, (
            "messages callable must be provided for GeminiApiRunner"
        )
        try:
            raw_messages = task_cfg.messages(prompt)

            # Concatenate system + user messages into a single prompt for Gemini
            system_parts = [
                m["content"] for m in raw_messages if m["role"] == "system"
            ]
            user_parts = [
                m["content"] for m in raw_messages if m["role"] != "system"
            ]
            full_prompt = "\n\n".join(system_parts + user_parts)

            generation_config = self._genai.types.GenerationConfig(
                max_output_tokens=task_cfg.max_tokens or 4096,
            )
            model = self._models[task_cfg.model]
            response = model.generate_content(  # type: ignore
                full_prompt,
                generation_config=generation_config,
            )
            return response.text
        except Exception as e:
            print(f"Gemini API call failed: {e}. Retrying...")
            return None

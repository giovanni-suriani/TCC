from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from verifier_agent.runner._base import BaseRunner
from verifier_agent.runner._register import register_runner

if TYPE_CHECKING:
    from verifier_agent._config import TaskConfig

_END_MARKER = "---END---"


@register_runner("manual")
class ManualRunner(BaseRunner):
    """Runner for manual interaction: prints the prompt to the terminal and reads
    the response from the terminal, bypassing any stdout/stderr redirection.

    Useful for testing the pipeline without API keys — copy the prompt into
    ChatGPT (or any LLM) and paste the response back.

    End your response by typing '---END---' on a new line and pressing Enter,
    or press Ctrl+D.
    """

    def _generate_output(self, task_cfg: TaskConfig, prompt: str) -> str | None:
        try:
            tty_out = open("/dev/tty", "w")
            tty_in = open("/dev/tty", "r")
        except OSError:
            # Fallback for non-Unix systems
            tty_out = sys.stderr
            tty_in = sys.stdin

        try:
            tty_out.write("\n" + "=" * 80 + "\n")
            # Only reprint the prompt when stdout is redirected to a file
            # (e.g. dispatch_benchmark.py). When stdout is the terminal,
            # _run_impl already printed it above.
            if not sys.stdout.isatty():
                tty_out.write("COPY THIS PROMPT INTO CHATGPT:\n")
                tty_out.write("=" * 80 + "\n")
                tty_out.write(prompt)
                tty_out.write("\n" + "=" * 80 + "\n")
            if task_cfg.extract_output_format == "code":
                tty_out.write(
                    "Paste the response below.\n"
                    "Dafny code must be wrapped in a ```dafny ... ``` block.\n"
                )
            else:
                tty_out.write("Paste the response below.\n")
            tty_out.write(
                f"When done, type '{_END_MARKER}' on a new line and press Enter"
                " (or press Ctrl+D):\n"
            )
            tty_out.write("=" * 80 + "\n")
            tty_out.flush()

            lines: list[str] = []
            try:
                while True:
                    line = tty_in.readline()
                    if not line:  # EOF (Ctrl+D)
                        break
                    if line.rstrip("\n") == _END_MARKER:
                        break
                    lines.append(line)
            except (EOFError, KeyboardInterrupt):
                pass

            response = "".join(lines).strip()
            return response or None
        finally:
            if tty_out is not sys.stderr:
                tty_out.close()
            if tty_in is not sys.stdin:
                tty_in.close()

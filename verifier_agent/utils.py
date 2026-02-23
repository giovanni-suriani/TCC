from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Any


def print_separator() -> None:
    print("+*" * 20)


def print_with_separator(msgs: list[Any] | None) -> None:
    print(*msgs if msgs else (msgs,), sep="\n" + "-" * 40 + "\n")


def get_method_name(program: str) -> str | None:
    """Extract the first method/function/lemma name from a Dafny program."""
    match = re.search(
        r"^\s*(?:method|function|lemma|predicate)\s+(\w+)",
        program,
        re.MULTILINE,
    )
    return match.group(1) if match else None


def set_method_name(program: str, new_name: str) -> str:
    """Replace the first method/function/lemma name in Dafny code."""
    return re.sub(
        r"(^\s*(?:method|function|lemma|predicate)\s+)(\w+)",
        lambda m: f"{m.group(1)}{new_name}",
        program,
        count=1,
        flags=re.MULTILINE,
    )


def strip_dafny_body(program: str) -> str:
    """Return only the method signature (requires/ensures), removing the body {}."""
    lines = program.splitlines()
    result = []
    brace_depth = 0
    body_started = False
    for line in lines:
        opens = line.count("{")
        closes = line.count("}")
        if opens > 0 and not body_started:
            body_started = True
            # Keep the line up to the opening brace if it has spec content
            pre = line.split("{")[0].rstrip()
            if pre:
                result.append(pre)
            brace_depth += opens - closes
        elif body_started:
            brace_depth += opens - closes
        else:
            result.append(line)
    return "\n".join(result)


def format_dafny_errors(errors: list[Any], max_lines: int | None = None) -> str:
    """Format a list of DafnyError objects into a human-readable string."""
    parts = []
    for err in errors:
        parts.append(f"Line {err.line}, Col {err.column}: {err.message}")
    text = "\n".join(parts)
    if max_lines:
        text = "\n".join(text.splitlines()[:max_lines])
    return text


def make_model_url_mapping(model_url_mapping: list[str]) -> dict[str, str]:
    assert len(model_url_mapping) % 2 == 0, (
        "Model URL mapping must have an even number of elements."
    )
    return {
        model_url_mapping[i]: model_url_mapping[i + 1]
        for i in range(0, len(model_url_mapping), 2)
    }

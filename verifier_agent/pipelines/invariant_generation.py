from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from verifier_agent._config import TaskConfig
from verifier_agent.dafny._engine import verify_program
from verifier_agent.pipelines._entry import entry_point
from verifier_agent.utils import print_separator, print_with_separator

if TYPE_CHECKING:
    from verifier_agent.pipelines._ctx import LogSession, VerificationContext


@dataclass
class LemmaGenerationConfig(TaskConfig):
    num_lemmas: int = field(default=3)
    split_marker: str = field(default="###")


def generate_helper_lemmas(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    max_attempts: int | None = 10,
    error_history: str = "",
) -> list[str] | None:
    """Stage 5: Generate auxiliary Dafny lemma statements (Claude).

    Analogous to generate_lemmas() in Prover Agent.
    Returns a list of informal lemma descriptions to be formalized.
    """
    lemma_cfg: LemmaGenerationConfig = ctx.cfg.lemma_generation
    if max_attempts is None:
        max_attempts = lemma_cfg.max_attempts
    if max_attempts <= 0:
        print("Max attempts reached for lemma generation.")
        return None

    prompt = lemma_cfg.prepare_prompt(
        program=ctx.program,
        dafny_header=ctx.dafny_header,
        num_lemmas=lemma_cfg.num_lemmas,
        error_history=error_history,
    )
    lemmas_raw = ctx.runner.run(
        lemma_cfg,
        prompt,
        ctx.log_dir,
        log_session.get_log_filename(lemma_cfg.filename),
        resume_from=ctx.resume_from,
    )

    if lemmas_raw:
        has_formalization = getattr(ctx.cfg, "formalization", None)
        lemmas = (
            formalize_lemmas(ctx, log_session, lemmas_raw=lemmas_raw)
            if has_formalization
            else _parse_nl_lemmas(lemmas_raw, lemma_cfg.split_marker, lemma_cfg.num_lemmas)
        )
        print("Generated lemmas:")
        print_with_separator(lemmas)
        if lemmas and len(lemmas) == lemma_cfg.num_lemmas:
            return lemmas

    if not max_attempts:
        print("Failed to generate lemmas.")
        return None

    print(
        f"Failed to generate lemmas. Retrying (remaining attempts: {max_attempts})..."
    )
    return generate_helper_lemmas(
        ctx, log_session, max_attempts=max_attempts - 1, error_history=error_history
    )


def _parse_nl_lemmas(raw: str, split_marker: str, num_lemmas: int) -> list[str] | None:
    """Parse raw LLM output into individual NL lemma descriptions."""
    lines = raw.splitlines()
    header_indices = [i for i, line in enumerate(lines) if line.startswith(split_marker)]
    if len(header_indices) < num_lemmas:
        print(f"Expected {num_lemmas} lemmas, found {len(header_indices)}.")
        return None
    segments = [
        "\n".join(lines[i + 1 : j]).strip()
        for i, j in zip(header_indices, header_indices[1:] + [None])
    ]
    return segments[:num_lemmas]


@dataclass
class FormalizationConfig(TaskConfig):
    split_marker: str = field(default="###")


def formalize_lemmas(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    lemmas_raw: str,
) -> list[str] | None:
    """Stage 5b: Formalize NL lemma descriptions into Dafny declarations (Gemini)."""
    formalization_cfg: FormalizationConfig = ctx.cfg.formalization
    lemma_cfg: LemmaGenerationConfig = ctx.cfg.lemma_generation

    nl_lemmas = _parse_nl_lemmas(
        lemmas_raw, lemma_cfg.split_marker, lemma_cfg.num_lemmas
    )
    if not nl_lemmas:
        print("No lemmas found in the raw output.")
        return None

    print(f"Formalizing {len(nl_lemmas)} lemmas...")
    formalized = [
        _formalize_one_lemma(ctx, idx + 1, nl_txt, log_session)
        for idx, nl_txt in enumerate(nl_lemmas)
    ]
    print("Formalized lemmas:")
    print_with_separator(formalized)
    return [lm for lm in formalized if lm]


def _formalize_one_lemma(
    ctx: VerificationContext,
    idx: int,
    nl_statement: str,
    log_session: LogSession,
    max_attempts: int | None = None,
) -> str | None:
    """Formalize a single NL lemma into a Dafny declaration."""
    formalization_cfg: FormalizationConfig = ctx.cfg.formalization
    if max_attempts is None:
        max_attempts = formalization_cfg.max_attempts
    if max_attempts <= 0:
        print(f"Failed to formalize lemma {idx}.")
        return None

    prompt = formalization_cfg.prepare_prompt(
        nl_statement=nl_statement,
        program_header=ctx.program,
        dafny_header=ctx.dafny_header,
    )
    formalized = ctx.runner.run(
        formalization_cfg,
        prompt,
        ctx.log_dir,
        log_session.with_suffix(str(idx)).get_log_filename(formalization_cfg.filename),
        resume_from=ctx.resume_from,
    )
    print(f"Formalization result for lemma {idx}:\n{formalized}")
    print_separator()

    if formalized:
        # Verify the lemma compiles (allow empty body)
        dafny_code = ctx.dafny_header + "\n" + formalized if ctx.dafny_header else formalized
        dafny_output = verify_program(ctx.workspace, dafny_code)
        print(f"Dafny output for lemma {idx}:\n{dafny_output}")
        print_separator()
        if dafny_output and dafny_output.is_verified():
            return formalized

    print(
        f"Failed to formalize lemma {idx}. Retrying (remaining attempts: {max_attempts})..."
    )
    return _formalize_one_lemma(
        ctx, idx, nl_statement, log_session, max_attempts - 1
    )


if __name__ == "__main__":
    entry_point(generate_helper_lemmas)

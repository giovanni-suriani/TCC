from __future__ import annotations

from typing import TYPE_CHECKING

from verifier_agent.pipelines._entry import entry_point
from verifier_agent.pipelines.annotation import make_annotation
from verifier_agent.pipelines.integration import integrate_lemmas
from verifier_agent.pipelines.invariant_generation import generate_helper_lemmas
from verifier_agent.utils import print_separator, print_with_separator

if TYPE_CHECKING:
    from verifier_agent.pipelines._ctx import LogSession, VerificationContext


def verify_with_lemmas(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    depth: int = 0,
) -> str | None:
    """Main orchestrator — analogous to make_proof_with_lemmas() in Prover Agent.

    Pipeline:
      Stage 1: Informal analysis (Claude)
      Stage 2: Annotation generation with selection (GPT-4o)
      Stage 4: Error-driven fix loop (GPT-4o)
      ── if all above fail ──
      Stage 5: Auxiliary lemma generation (Claude)
      Stage 5b: Lemma formalization (Gemini, optional)
      Stage 6: Recursive lemma proving
      Stage 7: Integration with proved lemmas (GPT-4o)
    """
    if not getattr(ctx.cfg, "skip_direct_proof", False) and (
        res := make_annotation(ctx, log_session, depth=depth)
    ):
        print(f"Program verified at depth {depth} without auxiliary lemmas.")
        return res

    print_separator()

    if depth == ctx.cfg.max_depth:
        print(f"Max depth reached for program:\n{ctx.program}")
        return None

    # Collect error history for lemma generation prompt
    error_history = _collect_error_history(ctx, log_session)

    lemmas = generate_helper_lemmas(
        ctx, log_session, error_history=error_history
    ) or []
    print_separator()
    print("Prepared lemmas:")
    print_with_separator(lemmas)
    print_separator()

    # Recursively prove each lemma
    proved_lemmas = [
        proved
        for i, lemma in enumerate(lemmas)
        if (
            proved := verify_with_lemmas(
                ctx.with_new_lemma(lemma),
                log_session.with_sub_dir(f"lemma{i}"),
                depth=depth + 1,
            )
        )
    ]

    print_separator()
    print("Proved lemmas:")
    print_with_separator(proved_lemmas)
    print_separator()

    # Add proved lemmas to the Dafny header for subsequent verification
    for lemma in proved_lemmas:
        if lemma not in ctx.dafny_header:
            ctx.dafny_header = (ctx.dafny_header + "\n\n" + lemma).strip()

    print("Final lemmas available:")
    for lemma in proved_lemmas:
        print(lemma)
    print_separator()

    return integrate_lemmas(ctx, log_session, lemmas=proved_lemmas, depth=depth)


def _collect_error_history(
    ctx: VerificationContext,
    log_session: LogSession,
) -> str:
    """Build a summary of verification errors from previous attempts."""
    history_parts = []
    for key, value in ctx.results.items():
        if key.endswith(".out") and hasattr(value, "errors"):
            errors = value.errors()
            if errors:
                history_parts.append(
                    "\n".join(f"  Line {e.line}: {e.message}" for e in errors)
                )
    return "\n---\n".join(history_parts) if history_parts else "No previous attempts."


if __name__ == "__main__":
    entry_point(verify_with_lemmas)

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from verifier_agent.dafny._engine import maybe_load_prev_output, verify_program
from verifier_agent.pipelines._entry import entry_point
from verifier_agent.pipelines.annotation import fix_annotation_loop
from verifier_agent.utils import print_separator

if TYPE_CHECKING:
    from verifier_agent.pipelines._ctx import LogSession, VerificationContext
    from verifier_agent.pipelines.annotation import AnnotationConfig


def make_initial_integration(
    ctx: VerificationContext,
    log_session: LogSession,
    lemmas: list[str],
) -> str | None:
    """Generate Dafny code for the main method using proved auxiliary lemmas."""
    integration_cfg: AnnotationConfig = ctx.cfg.integration
    prompt = integration_cfg.prepare_prompt(
        program=ctx.program,
        dafny_header=ctx.dafny_header,
        lemmas="\n\n".join(lemmas),
    )
    required_contents = integration_cfg.prepare_required_contents(
        program=ctx.program,
        lemmas="\n\n".join(lemmas),
    )
    res = ctx.runner.run(
        integration_cfg,
        prompt,
        ctx.log_dir,
        log_file := log_session.with_prefix("i_").get_log_filename(
            integration_cfg.filename
        ),
        resume_from=ctx.resume_from,
        required_contents=required_contents,
    )
    if res:
        ctx.results[log_file.as_posix()] = res
    return res


def make_initial_integration_with_selection(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    lemmas: list[str],
    depth: int = 0,
) -> str | None:
    annotation = None
    dafny_output = None
    num_errors_min = 1 << 30

    num_selections = (
        ns
        if isinstance(ns := ctx.cfg.integration.num_selections, int)
        else ns[depth]
    )

    for i in range(num_selections):
        print(f"Integration selection {i + 1} of {num_selections}")
        cur_log_session = log_session.with_suffix(f"_{i + 1}")
        cur_annotation = make_initial_integration(ctx, cur_log_session, lemmas)
        if not cur_annotation:
            print(f"Integration generation failed for selection {i + 1}.")
            continue

        cur_dafny_output = maybe_load_prev_output(
            ctx.resume_from,
            output_file := cur_log_session.get_log_filename(
                ctx.cfg.integration.filename
            ).with_suffix(".out"),
            cur_annotation,
        ) or verify_program(ctx.workspace, cur_annotation)

        if not cur_dafny_output:
            print(f"Could not get Dafny output for selection {i + 1}.")
            continue

        (output_path := (Path(ctx.log_dir) / output_file)).parent.mkdir(
            parents=True, exist_ok=True
        )
        cur_dafny_output.save(output_path)
        print("Dafny output:")
        print(cur_dafny_output)

        if cur_dafny_output.is_verified():
            print("Integration verified!")
            return cur_annotation

        if (num_errors := cur_dafny_output.num_errors) < num_errors_min:
            num_errors_min = num_errors
            annotation = cur_annotation
            dafny_output = cur_dafny_output

    if annotation is None:
        print("No valid integration found after all selections.")
        return None

    cur_log_session = log_session.with_suffix("_best")
    annotation_file = cur_log_session.get_log_filename(ctx.cfg.integration.filename)
    (Path(ctx.log_dir) / annotation_file).write_text(annotation)
    ctx.results[annotation_file.as_posix()] = annotation
    assert dafny_output is not None
    dafny_output.save(
        Path(ctx.log_dir) / (output_file := annotation_file.with_suffix(".out"))
    )
    ctx.results[output_file.as_posix()] = dafny_output
    print(f"Integration could not be verified after {num_selections} selections.")
    return None


def integrate_lemmas(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    lemmas: list[str] | None = None,
    depth: int = 0,
) -> str | None:
    """Stage 7: Prove the main method using verified auxiliary lemmas."""
    print("Integrating with lemmas:")
    lemmas = lemmas or getattr(ctx.cfg, "lemmas", None) or []
    for lemma in lemmas:
        print(lemma)
    print_separator()
    return make_initial_integration_with_selection(
        ctx,
        log_session.with_prefix("i_"),
        lemmas=lemmas,
        depth=depth,
    ) or fix_annotation_loop(
        ctx,
        ctx.cfg.fix_integration,
        log_session.with_prefix("i_"),
        depth=depth,
        lemmas=lemmas,
    )


if __name__ == "__main__":
    entry_point(integrate_lemmas)

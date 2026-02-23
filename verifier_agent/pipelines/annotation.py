from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from verifier_agent._config import TaskConfig
from verifier_agent.dafny._engine import maybe_load_prev_output, verify_program
from verifier_agent.pipelines._entry import entry_point
from verifier_agent.utils import format_dafny_errors, print_separator

if TYPE_CHECKING:
    from verifier_agent.dafny._base import DafnyOutputBase
    from verifier_agent.pipelines._ctx import LogSession, VerificationContext


def make_informal_analysis(
    ctx: VerificationContext,
    log_session: LogSession,
) -> str | None:
    """Stage 1: Informal reasoning about the program (Claude).

    Generates a natural language analysis of the algorithm, identifying
    key invariants and proof strategy before formal annotation.
    """
    analysis_cfg: TaskConfig = ctx.cfg.informal_analysis
    prompt = analysis_cfg.prepare_prompt(
        program=ctx.program,
        dafny_header=ctx.dafny_header,
    )
    res = ctx.runner.run(
        analysis_cfg,
        prompt,
        ctx.log_dir,
        log_file=(log_file := log_session.get_log_filename(analysis_cfg.filename)),
        resume_from=ctx.resume_from,
    )
    if res:
        ctx.results[log_file.as_posix()] = res
    return res


@dataclass
class AnnotationConfig(TaskConfig):
    num_selections: int | list[int] = field(default=32)


def make_initial_annotation(
    ctx: VerificationContext,
    log_session: LogSession,
) -> str | None:
    """Stage 2: Generate Dafny code with loop invariants (GPT-4o)."""
    annotation_cfg: AnnotationConfig = ctx.cfg.annotation
    analysis_key = log_session.get_log_filename(ctx.cfg.informal_analysis.filename)
    analysis = ctx.results.get(analysis_key.as_posix())
    prompt = annotation_cfg.prepare_prompt(
        program=ctx.program,
        dafny_header=ctx.dafny_header,
        analysis=analysis or "",
    )
    required_contents = annotation_cfg.prepare_required_contents(
        program=ctx.program,
    )
    res = ctx.runner.run(
        annotation_cfg,
        prompt,
        ctx.log_dir,
        log_file := log_session.get_log_filename(annotation_cfg.filename),
        required_contents=required_contents,
        resume_from=ctx.resume_from,
    )
    if res:
        ctx.results[log_file.as_posix()] = res
    return res


def make_initial_annotation_with_selection(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    depth: int = 0,
) -> str | None:
    """Try multiple annotation attempts, return first verified or best (fewest errors)."""
    annotation = None
    dafny_output = None
    num_errors_min = 1 << 30

    num_selections = (
        ns
        if isinstance(ns := ctx.cfg.annotation.num_selections, int)
        else ns[depth]
    )

    for i in range(num_selections):
        print(f"Selection {i + 1} of {num_selections}")
        cur_log_session = log_session.with_suffix(f"_{i + 1}")

        # Stage 1: informal analysis (run once, then reuse)
        if i == 0:
            make_informal_analysis(ctx, cur_log_session)

        cur_annotation = make_initial_annotation(ctx, cur_log_session)
        if not cur_annotation:
            print(f"Annotation generation failed for selection {i + 1}.")
            continue

        cur_dafny_output = maybe_load_prev_output(
            ctx.resume_from,
            output_file := cur_log_session.get_log_filename(
                ctx.cfg.annotation.filename
            ).with_suffix(".out"),
            cur_annotation,
        ) or verify_program(ctx.workspace, cur_annotation)

        if cur_dafny_output is None:
            print(f"Could not get Dafny output for selection {i + 1}.")
            continue

        (output_path := (Path(ctx.log_dir) / output_file)).parent.mkdir(
            parents=True, exist_ok=True
        )
        cur_dafny_output.save(output_path)
        print("Dafny output:")
        print(cur_dafny_output)

        if cur_dafny_output.is_verified():
            print("Annotation verified!")
            return cur_annotation

        if (num_errors := cur_dafny_output.num_errors) < num_errors_min:
            num_errors_min = num_errors
            annotation = cur_annotation
            dafny_output = cur_dafny_output

    if annotation is None:
        print("No valid annotation found after all selections.")
        return None

    # Save best candidate
    best_log_session = log_session.with_suffix("_best")
    annotation_file = best_log_session.get_log_filename(ctx.cfg.annotation.filename)
    (Path(ctx.log_dir) / annotation_file).write_text(annotation)
    ctx.results[annotation_file.as_posix()] = annotation
    assert dafny_output is not None
    dafny_output.save(
        Path(ctx.log_dir) / (output_file := annotation_file.with_suffix(".out"))
    )
    ctx.results[output_file.as_posix()] = dafny_output
    print(f"Annotation could not be verified after {num_selections} selections.")
    print(f"Least number of errors: {num_errors_min}.")
    return None


@dataclass
class FixAnnotationConfig(TaskConfig):
    max_fix_attempts: int | list[int] = field(default=50)
    max_error_lines: int | None = field(default=30)


def _fix_annotation(
    ctx: VerificationContext,
    fix_cfg: FixAnnotationConfig,
    prev_code: str,
    prev_dafny_output: DafnyOutputBase,
    log_session: LogSession,
    *,
    lemmas: list[str] | None = None,
) -> str | None:
    errors = prev_dafny_output.errors(fix_cfg.max_error_lines)
    error_messages = format_dafny_errors(errors, fix_cfg.max_error_lines)
    print_separator()
    prompt = fix_cfg.prepare_prompt(
        program=ctx.program,
        dafny_header=ctx.dafny_header,
        current_code=prev_code,
        error_messages=error_messages,
        lemmas="\n\n".join(lemmas) if lemmas else "",
    )
    required_contents = fix_cfg.prepare_required_contents(
        program=ctx.program,
    )
    return ctx.runner.run(
        fix_cfg,
        prompt,
        ctx.log_dir,
        log_session.get_log_filename(fix_cfg.filename),
        required_contents=required_contents,
        resume_from=ctx.resume_from,
    )


def fix_annotation_loop(
    ctx: VerificationContext,
    fix_cfg: FixAnnotationConfig,
    log_session: LogSession,
    *,
    depth: int = 0,
    lemmas: list[str] | None = None,
) -> str | None:
    """Stage 4: Iteratively fix Dafny verification errors (GPT-4o)."""
    best_log_session = log_session.with_suffix("_best")
    best_file = best_log_session.get_log_filename(ctx.cfg.annotation.filename)
    prev_code = ctx.results.get(best_file.as_posix())
    if not prev_code:
        print("No initial annotation to fix.")
        return None
    prev_dafny_output: DafnyOutputBase = ctx.results[
        best_file.with_suffix(".out").as_posix()
    ]

    max_fix_attempts = (
        fa if isinstance(fa := fix_cfg.max_fix_attempts, int) else fa[depth]
    )

    for i in range(max_fix_attempts):
        print(f"Fixing annotation (attempt {i + 1})...")
        cur_log_session = log_session.with_suffix(f"_{i + 1}")
        revised_code = _fix_annotation(
            ctx, fix_cfg, prev_code, prev_dafny_output, cur_log_session, lemmas=lemmas
        )
        if not revised_code:
            print(f"Annotation fixing failed at attempt {i + 1}.")
            continue

        cur_dafny_output = maybe_load_prev_output(
            ctx.resume_from,
            output_file := cur_log_session.get_log_filename(
                fix_cfg.filename
            ).with_suffix(".out"),
            revised_code,
        ) or verify_program(ctx.workspace, revised_code)

        if cur_dafny_output is None:
            print("Could not get Dafny output.")
            continue

        (output_path := (Path(ctx.log_dir) / output_file)).parent.mkdir(
            parents=True, exist_ok=True
        )
        cur_dafny_output.save(output_path)
        print("Dafny output:")
        print(cur_dafny_output)

        if cur_dafny_output.is_verified():
            print("Annotation verified after fix!")
            return revised_code

        prev_code = revised_code
        prev_dafny_output = cur_dafny_output

    print(f"Annotation could not be fixed after {max_fix_attempts} attempts.")
    return None


def make_annotation(
    ctx: VerificationContext,
    log_session: LogSession,
    *,
    depth: int = 0,
) -> str | None:
    """Combine selection (Stage 2) + fix loop (Stage 4)."""
    return make_initial_annotation_with_selection(
        ctx, log_session, depth=depth
    ) or fix_annotation_loop(
        ctx, ctx.cfg.fix_annotation, log_session, depth=depth
    )


if __name__ == "__main__":
    entry_point(make_annotation)

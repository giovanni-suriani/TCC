"""Parallel benchmark execution for the software verifier agent.

Analogous to dispatch_benchmark.py in the Prover Agent.

Usage:
    python dispatch_benchmark.py \
        --config three_models \
        --benchmark dafnybench \
        --phase test \
        --num_workers 8

Ablation studies:
    python dispatch_benchmark.py --config claude_only  --benchmark dafnybench ...
    python dispatch_benchmark.py --config gpt4o_only   --benchmark dafnybench ...
    python dispatch_benchmark.py --config gemini_only  --benchmark dafnybench ...
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import traceback
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from multiprocessing import Manager
from pathlib import Path
from typing import TYPE_CHECKING, cast

from verifier_agent import (
    LogSession,
    UnifiedRunner,
    VerificationContext,
    integrate_lemmas,
    load_config,
    make_annotation,
    verify_with_lemmas,
)

if TYPE_CHECKING:
    from multiprocessing.managers import DictProxy, ValueProxy
    from threading import Lock

    from verifier_agent import EntryFn


def worker(
    args: argparse.Namespace,
    program_id: int,
    program: str,
    resume_from: str | None,
    counter: ValueProxy[int],
    pid_dict: DictProxy[int, int],
    lock: Lock,
) -> None:
    process_id = os.getpid()
    with lock:
        if process_id not in pid_dict:
            pid_dict[process_id] = counter.value
        counter.value += 1
        worker_id = pid_dict[process_id]

    print("+=" * 40)
    print(f"[{program_id}] (worker: {worker_id})")
    print(program)
    print("-" * 80)

    cfg = load_config(args.config, args.additional_name)
    runner = UnifiedRunner()

    log_dir = Path(
        f"runs/{args.benchmark}_{args.phase}_{cfg.config_name}_{args.timestamp}"
        f"/program{program_id}"
    )
    log_dir.mkdir(parents=True, exist_ok=True)

    ctx = VerificationContext(
        cfg,
        program,
        log_dir,
        args.dafny_workspace,
        runner,
        resume_from and Path(f"runs/{resume_from}/program{program_id}"),
    )
    log_session = LogSession()

    with open(log_dir / "logs.txt", "w") as log_file:
        with redirect_stdout(log_file), redirect_stderr(log_file):
            try:
                registry: dict[str, EntryFn] = {
                    "make_annotation": make_annotation,
                    "integrate_lemmas": integrate_lemmas,
                    "verify_with_lemmas": verify_with_lemmas,
                }
                registry[args.dispatch_fn](ctx, log_session)
            except Exception:
                traceback.print_exc()


def _make_resume_map(
    resume_map_raw: list[str],
    num_programs: int,
) -> list[str | None]:
    resume_map: list[str | None] = [None] * num_programs
    if not resume_map_raw:
        return resume_map
    assert len(resume_map_raw) % 2 == 0, (
        "Resume map must have an even number of elements."
    )
    for i in range(0, len(resume_map_raw), 2):
        resume_map[int(resume_map_raw[i])] = resume_map_raw[i + 1]
    for i in range(1, len(resume_map)):
        if not resume_map[i]:
            resume_map[i] = resume_map[i - 1]
    return resume_map


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=str, default="three_models")
    parser.add_argument("--dafny_workspace", type=str, default="dafny_workspace")
    parser.add_argument("--dispatch_fn", type=str, default="verify_with_lemmas")
    parser.add_argument("--additional_name", type=str)
    parser.add_argument("--timestamp", type=str, required=False)
    parser.add_argument("--benchmark", type=str, default="dafnybench")
    parser.add_argument("--phase", type=str, default="test")
    parser.add_argument("--num_workers", type=int, default=8)
    parser.add_argument("--range_min", type=int)
    parser.add_argument("--range_max", type=int)
    parser.add_argument("--programs", nargs="*", type=int)
    parser.add_argument("--exclude_programs", nargs="*", type=int)
    parser.add_argument(
        "--resume_map",
        nargs="*",
        type=str,
        help=(
            "Mapping of program indices to log directories for resuming runs. "
            "Specify pairs: <program_index> <log_directory>."
        ),
    )
    args = parser.parse_args()

    args.timestamp = args.timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")

    with open(Path("benchmark") / args.benchmark / f"{args.phase}.json") as f:
        programs = json.load(f)

    program_ids = cast(list[int], args.programs) or list(
        range(args.range_min or 0, args.range_max or len(programs))
    )
    if args.exclude_programs:
        program_ids = [i for i in program_ids if i not in args.exclude_programs]

    resume_map = _make_resume_map(args.resume_map or [], len(programs))

    with Manager() as manager:
        counter = manager.Value("i", 0)
        pid_dict = manager.dict()
        lock = manager.Lock()

        with concurrent.futures.ProcessPoolExecutor(
            max_workers=args.num_workers
        ) as executor:
            futures = {
                executor.submit(
                    worker,
                    args,
                    i,
                    programs[i],
                    resume_map[i],
                    counter,
                    pid_dict,
                    lock,
                ): i
                for i in program_ids
            }
            for future in concurrent.futures.as_completed(futures):
                future.result()

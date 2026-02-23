from __future__ import annotations

import argparse
import traceback
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from typing import Concatenate, ParamSpec

from verifier_agent._config import load_config
from verifier_agent.pipelines._ctx import LogSession, VerificationContext
from verifier_agent.runner.unified import UnifiedRunner

P = ParamSpec("P")

EntryFn = Callable[Concatenate[VerificationContext, LogSession, P], str | list[str] | None]


def entry_point(entry_fn: EntryFn) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=str, default="three_models")
    parser.add_argument("--dafny_workspace", type=str, default="dafny_workspace")
    parser.add_argument("--additional_name", type=str)
    parser.add_argument("--timestamp", type=str, required=False)
    parser.add_argument("--resume_from", type=str)
    args = parser.parse_args()

    cfg = load_config(args.config, args.additional_name)
    runner = UnifiedRunner()
    timestamp = args.timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    log_dir = Path(f"runs/run-{cfg.config_name}-{timestamp}")
    log_dir.mkdir(parents=True, exist_ok=True)

    ctx = VerificationContext(
        cfg,
        cfg.program,
        log_dir,
        args.dafny_workspace,
        runner,
        args.resume_from and Path(f"runs/{args.resume_from}"),
    )
    log_session = LogSession()

    with open(log_dir / "logs.txt", "w") as log_file:
        with redirect_stdout(log_file), redirect_stderr(log_file):
            try:
                entry_fn(ctx, log_session)
            except Exception:
                traceback.print_exc()

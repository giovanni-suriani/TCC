"""Run the verification pipeline for a single program interactively.

Unlike dispatch_benchmark.py, this script does NOT redirect stdout/stderr,
so prompts appear in the terminal and can be copied into ChatGPT.

Usage:
    # Use the default BubbleSort example from the config:
    python run_single.py --config manual

    # Use a custom .dfy file (signature + spec only, no body):
    python run_single.py --config manual --program_file path/to/method.dfy
"""
from __future__ import annotations

import argparse
import traceback
from datetime import datetime
from pathlib import Path

# Import the manual runner before UnifiedRunner so it gets registered.
import verifier_agent.runner.manual  # noqa: F401

from verifier_agent import (
    LogSession,
    UnifiedRunner,
    VerificationContext,
    load_config,
    verify_with_lemmas,
)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a single Dafny verification interactively."
    )
    parser.add_argument("--config", type=str, default="manual")
    parser.add_argument("--dafny_workspace", type=str, default="dafny_workspace")
    parser.add_argument("--additional_name", type=str)
    parser.add_argument("--timestamp", type=str)
    parser.add_argument("--resume_from", type=str)
    parser.add_argument(
        "--program_file",
        type=str,
        help="Path to a .dfy file with the method signature + spec (no body).",
    )
    args = parser.parse_args()

    cfg = load_config(args.config, args.additional_name)
    runner = UnifiedRunner()
    timestamp = args.timestamp or datetime.now().strftime("%Y%m%d-%H%M%S")
    log_dir = Path(f"runs/run-{cfg.config_name}-{timestamp}")
    log_dir.mkdir(parents=True, exist_ok=True)

    program: str = cfg.program
    if args.program_file:
        program = Path(args.program_file).read_text()

    ctx = VerificationContext(
        cfg,
        program,
        log_dir,
        args.dafny_workspace,
        runner,
        args.resume_from and Path(f"runs/{args.resume_from}"),
    )
    log_session = LogSession()

    print(f"Log directory: {log_dir}")
    print(f"Config:        {cfg.config_name}")
    print("=" * 80)
    print("Program:")
    print(program)
    print("=" * 80)

    try:
        result = verify_with_lemmas(ctx, log_session)
        print("=" * 80)
        if result:
            print("VERIFICATION SUCCESSFUL!")
            print(result)
        else:
            print("VERIFICATION FAILED.")
    except Exception:
        traceback.print_exc()


if __name__ == "__main__":
    main()

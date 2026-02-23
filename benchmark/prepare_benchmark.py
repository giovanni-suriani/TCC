"""Download and prepare the DafnyBench dataset.

DafnyBench source: https://github.com/microsoft/dafny-bench
or the HuggingFace version at: namin/dafny-synthesis

Usage:
    python benchmark/prepare_benchmark.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def _strip_body(dafny_code: str) -> str:
    """Remove method body, keeping only signature + spec (requires/ensures)."""
    lines = dafny_code.splitlines()
    result = []
    brace_depth = 0
    in_body = False

    for line in lines:
        opens = line.count("{")
        closes = line.count("}")

        if opens > 0 and not in_body:
            in_body = True
            pre = line.split("{")[0].rstrip()
            if pre:
                result.append(pre)
            brace_depth += opens - closes
        elif in_body:
            brace_depth += opens - closes
            if brace_depth <= 0:
                in_body = False
        else:
            result.append(line)

    return "\n".join(result).rstrip()


def prepare_from_huggingface(output_dir: Path, split: str = "test") -> None:
    """Download DafnyBench from HuggingFace and prepare for the benchmark."""
    try:
        from datasets import load_dataset
    except ImportError:
        print("Install datasets: pip install datasets")
        return

    print(f"Downloading DafnyBench ({split} split)...")
    # Try known HuggingFace datasets with Dafny programs
    dataset = load_dataset("namin/dafny-synthesis", split=split)

    programs = []
    for item in dataset:
        code = item.get("dafny_code") or item.get("code") or ""
        if code:
            # Strip body to get method signature + spec only
            signature = _strip_body(code)
            programs.append(signature)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{split}.json"
    with open(output_path, "w") as f:
        json.dump(programs, f, indent=2)
    print(f"Saved {len(programs)} programs to {output_path}")


def prepare_from_local(dfy_dir: Path, output_dir: Path, split: str = "test") -> None:
    """Prepare from a local directory of .dfy files."""
    dfy_files = sorted(dfy_dir.glob("**/*.dfy"))
    programs = []
    for dfy_file in dfy_files:
        code = dfy_file.read_text(encoding="utf-8")
        # Extract individual method/function blocks
        for match in re.finditer(
            r"(method|function|lemma)\s+\w+.*?(?=\n(?:method|function|lemma|\Z))",
            code,
            re.DOTALL,
        ):
            signature = _strip_body(match.group(0))
            if "requires" in signature or "ensures" in signature:
                programs.append(signature)

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{split}.json"
    with open(output_path, "w") as f:
        json.dump(programs, f, indent=2)
    print(f"Saved {len(programs)} programs to {output_path}")


def prepare_sample(output_dir: Path) -> None:
    """Create a small sample dataset for local testing."""
    samples = [
        """\
method BubbleSort(arr: array<int>)
  requires arr != null
  ensures forall i, j :: 0 <= i < j < arr.Length ==> arr[i] <= arr[j]
  ensures multiset(arr[..]) == multiset(old(arr[..]))
  modifies arr""",
        """\
method BinarySearch(arr: array<int>, key: int) returns (index: int)
  requires arr != null
  requires forall i, j :: 0 <= i < j < arr.Length ==> arr[i] <= arr[j]
  ensures index == -1 || (0 <= index < arr.Length && arr[index] == key)
  ensures index >= 0 || (forall i :: 0 <= i < arr.Length ==> arr[i] != key)""",
        """\
method ReverseArray(arr: array<int>) returns (rev: array<int>)
  requires arr != null
  ensures fresh(rev)
  ensures rev.Length == arr.Length
  ensures forall i :: 0 <= i < arr.Length ==> rev[i] == arr[arr.Length - 1 - i]""",
        """\
method FindMax(arr: array<int>) returns (max: int)
  requires arr != null && arr.Length > 0
  ensures forall i :: 0 <= i < arr.Length ==> arr[i] <= max
  ensures exists i :: 0 <= i < arr.Length && arr[i] == max""",
        """\
method CountOccurrences(arr: array<int>, key: int) returns (count: int)
  requires arr != null
  ensures count == |set i | 0 <= i < arr.Length && arr[i] == key|""",
    ]

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "test.json"
    with open(output_path, "w") as f:
        json.dump(samples, f, indent=2)
    print(f"Saved {len(samples)} sample programs to {output_path}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--source",
        choices=["huggingface", "local", "sample"],
        default="sample",
    )
    parser.add_argument("--local_dir", type=str, default="benchmark/dafnybench")
    parser.add_argument("--output_dir", type=str, default="benchmark/dafnybench")
    parser.add_argument("--split", type=str, default="test")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)

    if args.source == "huggingface":
        prepare_from_huggingface(output_dir, args.split)
    elif args.source == "local":
        prepare_from_local(Path(args.local_dir), output_dir, args.split)
    else:
        prepare_sample(output_dir)

"""Main configuration: Claude (reasoning) + GPT-4o (formal) + Gemini (formalization).

This is the full system described in the TCC architecture.
"""
from __future__ import annotations

from verifier_agent._config import TaskConfig
from verifier_agent.pipelines.annotation import AnnotationConfig, FixAnnotationConfig
from verifier_agent.pipelines.invariant_generation import (
    FormalizationConfig,
    LemmaGenerationConfig,
)

# ── Global settings ────────────────────────────────────────────────────────────

max_depth = 1          # Recursion depth for auxiliary lemma generation
verifier = "dafny"    # Verification backend
dafny_header = ""     # Dafny module-level declarations (updated at runtime)

# A sample program for standalone runs (--dispatch_fn entry_point)
program = """\
method BubbleSort(arr: array<int>)
  requires arr != null
  ensures forall i, j :: 0 <= i < j < arr.Length ==> arr[i] <= arr[j]
  ensures multiset(arr[..]) == multiset(old(arr[..]))
  modifies arr
"""

# ── Prompt templates ───────────────────────────────────────────────────────────

_INFORMAL_ANALYSIS_PROMPT = """\
You are an expert in formal software verification using Dafny.

Analyze the following Dafny method specification:

{dafny_header}
{program}

Explain in natural language:
1. What the algorithm must accomplish
2. The simplest correct implementation strategy
3. Which loop invariants will be necessary and why
4. What edge cases or mathematical properties are relevant

Be concise and precise. Focus on what will help formalize the proof."""

_ANNOTATION_PROMPT = """\
You are an expert Dafny programmer.

{analysis}

Based on the analysis above, implement the following Dafny method with \
correct loop invariants and assertions:

{dafny_header}
{program}

Requirements:
- Include all loop invariants (invariant ...) needed for verification
- Include decreases clauses for termination if needed
- Include intermediate assert statements if they help Dafny

Return only the complete Dafny method (including signature) in a \
```dafny``` code block."""

_FIX_ANNOTATION_PROMPT = """\
You are an expert Dafny programmer.

The following Dafny code failed verification:

```dafny
{current_code}
```

Dafny verification errors:
{error_messages}

{lemmas}

Fix the specific errors indicated above.
Return the corrected complete Dafny code in a ```dafny``` code block."""

_LEMMA_GENERATION_PROMPT = """\
You are an expert in formal software verification using Dafny.

The following Dafny method could not be verified directly:

{dafny_header}
{program}

Verification error history:
{error_history}

Suggest exactly {num_lemmas} auxiliary lemmas that would help prove this method. \
These lemmas can capture useful mathematical properties, structural invariants, \
or facts about permutations, sorted sequences, etc.

Format your response as follows (one block per lemma):

### 1: <title>
<Natural language description of what the lemma states and why it is useful>

### 2: <title>
<Natural language description>

### 3: <title>
<Natural language description>"""

_FORMALIZATION_PROMPT = """\
You are an expert Dafny programmer.

Formalize the following lemma as a Dafny lemma with requires/ensures:

{nl_statement}

Context (relevant types and declarations):
{program_header}

Requirements:
- Write only the lemma signature (requires/ensures clauses)
- Use `{{}}` as the lemma body — Dafny/Z3 will prove it automatically
- Choose a descriptive camelCase name

Return the Dafny lemma in a ```dafny``` code block."""

_INTEGRATION_PROMPT = """\
You are an expert Dafny programmer.

The following auxiliary lemmas have been verified:

```dafny
{lemmas}
```

Using these lemmas, implement the following Dafny method:

{dafny_header}
{program}

Call the lemmas wherever they are useful. Include all necessary \
loop invariants and assertions.

Return the complete Dafny code (lemmas + method implementation) in a \
```dafny``` code block."""

# ── Task configurations ────────────────────────────────────────────────────────

# Stage 1: Informal reasoning (Claude)
informal_analysis = TaskConfig(
    model="claude-opus-4-5",
    runner_type="claude_api",
    filename="analysis.txt",
    extract_output_format="text",
    max_tokens=4096,
    max_attempts=3,
    prompt=_INFORMAL_ANALYSIS_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 2: Annotation generation (GPT-4o)
annotation = AnnotationConfig(
    model="gpt-4o",
    runner_type="openai_api",
    filename="Target.dfy",
    extract_output_format="code",
    max_tokens=2048,
    max_attempts=5,
    num_selections=[32, 10],   # [depth 0, depth 1]
    prompt=_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 4: Error-driven fix loop (GPT-4o)
fix_annotation = FixAnnotationConfig(
    model="gpt-4o",
    runner_type="openai_api",
    filename="fix.dfy",
    extract_output_format="code",
    max_tokens=2048,
    max_attempts=3,
    max_fix_attempts=[50, 15],  # [depth 0, depth 1]
    prompt=_FIX_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 5: Lemma generation (Claude)
lemma_generation = LemmaGenerationConfig(
    model="claude-opus-4-5",
    runner_type="claude_api",
    filename="lemmas.txt",
    extract_output_format="text",
    max_tokens=2048,
    max_attempts=3,
    num_lemmas=3,
    prompt=_LEMMA_GENERATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 5b: Lemma formalization (Gemini)
formalization = FormalizationConfig(
    model="gemini-2.0-flash",
    runner_type="gemini_api",
    filename="formal_lemma.dfy",
    extract_output_format="code",
    max_tokens=1024,
    max_attempts=3,
    prompt=_FORMALIZATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 7: Integration (GPT-4o)
integration = AnnotationConfig(
    model="gpt-4o",
    runner_type="openai_api",
    filename="Target.dfy",
    extract_output_format="code",
    max_tokens=2048,
    max_attempts=5,
    num_selections=[20, 5],    # [depth 0, depth 1]
    prompt=_INTEGRATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 7 fix: Fix integration errors (GPT-4o)
fix_integration = FixAnnotationConfig(
    model="gpt-4o",
    runner_type="openai_api",
    filename="fix_integration.dfy",
    extract_output_format="code",
    max_tokens=2048,
    max_attempts=3,
    max_fix_attempts=[20, 5],  # [depth 0, depth 1]
    prompt=_FIX_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

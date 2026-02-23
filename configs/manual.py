"""Manual config: all LLM interactions are performed by the user.

Use this config when you want to test the pipeline without API keys.
The system will print each prompt to the terminal and wait for you to paste
the response from ChatGPT (or any other LLM).

Usage:
    python run_single.py --config manual
    python run_single.py --config manual --program_file path/to/method.dfy
"""
from __future__ import annotations

from configs.three_models import (
    _ANNOTATION_PROMPT,
    _FIX_ANNOTATION_PROMPT,
    _FORMALIZATION_PROMPT,
    _INFORMAL_ANALYSIS_PROMPT,
    _INTEGRATION_PROMPT,
    _LEMMA_GENERATION_PROMPT,
    dafny_header,
    max_depth,
    program,
    verifier,
)
from verifier_agent._config import TaskConfig
from verifier_agent.pipelines.annotation import AnnotationConfig, FixAnnotationConfig
from verifier_agent.pipelines.invariant_generation import (
    FormalizationConfig,
    LemmaGenerationConfig,
)

_MODEL = "manual"
_RUNNER = "manual"

# Stage 1: Informal reasoning
informal_analysis = TaskConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="analysis.txt",
    extract_output_format="text",
    max_attempts=3,
    prompt=_INFORMAL_ANALYSIS_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 2: Annotation generation — 1 attempt per round (you are the LLM)
annotation = AnnotationConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="Target.dfy",
    extract_output_format="code",
    max_attempts=3,
    num_selections=[1, 1],
    prompt=_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 4: Error-driven fix loop — many iterations allowed
fix_annotation = FixAnnotationConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="fix.dfy",
    extract_output_format="code",
    max_attempts=3,
    max_fix_attempts=[99, 10],
    prompt=_FIX_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 5: Lemma generation
lemma_generation = LemmaGenerationConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="lemmas.txt",
    extract_output_format="text",
    max_attempts=3,
    num_lemmas=3,
    prompt=_LEMMA_GENERATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 5b: Lemma formalization
formalization = FormalizationConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="formal_lemma.dfy",
    extract_output_format="code",
    max_attempts=3,
    prompt=_FORMALIZATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 7: Integration
integration = AnnotationConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="Target.dfy",
    extract_output_format="code",
    max_attempts=3,
    num_selections=[1, 1],
    prompt=_INTEGRATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

# Stage 7 fix: Fix integration errors
fix_integration = FixAnnotationConfig(
    model=_MODEL,
    runner_type=_RUNNER,
    filename="fix_integration.dfy",
    extract_output_format="code",
    max_attempts=3,
    max_fix_attempts=[99, 10],
    prompt=_FIX_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

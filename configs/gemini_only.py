"""Ablation config: all stages use Gemini only.

Used to measure the contribution of multi-LLM specialization.
"""
from __future__ import annotations

from configs.three_models import (
    _ANNOTATION_PROMPT,
    _FIX_ANNOTATION_PROMPT,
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
from verifier_agent.pipelines.invariant_generation import LemmaGenerationConfig

_MODEL = "gemini-2.0-flash"
_RUNNER = "gemini_api"

informal_analysis = TaskConfig(
    model=_MODEL, runner_type=_RUNNER,
    filename="analysis.txt", extract_output_format="text",
    max_tokens=4096, max_attempts=3,
    prompt=_INFORMAL_ANALYSIS_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

annotation = AnnotationConfig(
    model=_MODEL, runner_type=_RUNNER,
    filename="Target.dfy", extract_output_format="code",
    max_tokens=2048, max_attempts=5, num_selections=[32, 10],
    prompt=_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

fix_annotation = FixAnnotationConfig(
    model=_MODEL, runner_type=_RUNNER,
    filename="fix.dfy", extract_output_format="code",
    max_tokens=2048, max_attempts=3, max_fix_attempts=[50, 15],
    prompt=_FIX_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

lemma_generation = LemmaGenerationConfig(
    model=_MODEL, runner_type=_RUNNER,
    filename="lemmas.txt", extract_output_format="text",
    max_tokens=2048, max_attempts=3, num_lemmas=3,
    prompt=_LEMMA_GENERATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

integration = AnnotationConfig(
    model=_MODEL, runner_type=_RUNNER,
    filename="Target.dfy", extract_output_format="code",
    max_tokens=2048, max_attempts=5, num_selections=[20, 5],
    prompt=_INTEGRATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

fix_integration = FixAnnotationConfig(
    model=_MODEL, runner_type=_RUNNER,
    filename="fix_integration.dfy", extract_output_format="code",
    max_tokens=2048, max_attempts=3, max_fix_attempts=[20, 5],
    prompt=_FIX_ANNOTATION_PROMPT,
    messages=lambda p: [{"role": "user", "content": p}],
)

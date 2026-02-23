from __future__ import annotations

__version__ = "0.1.0"

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from verifier_agent._config import Config, TaskConfig, load_config
    from verifier_agent.pipelines._ctx import LogSession, VerificationContext
    from verifier_agent.pipelines._entry import EntryFn
    from verifier_agent.pipelines.annotation import make_annotation
    from verifier_agent.pipelines.integration import integrate_lemmas
    from verifier_agent.pipelines.invariant_generation import generate_helper_lemmas
    from verifier_agent.pipelines.whole_process import verify_with_lemmas
    from verifier_agent.runner.unified import UnifiedRunner


def __getattr__(name: str) -> object:
    if name == "VerificationContext":
        from verifier_agent.pipelines._ctx import VerificationContext
        return VerificationContext
    if name == "LogSession":
        from verifier_agent.pipelines._ctx import LogSession
        return LogSession
    if name == "UnifiedRunner":
        from verifier_agent.runner.unified import UnifiedRunner
        return UnifiedRunner
    if name == "load_config":
        from verifier_agent._config import load_config
        return load_config
    if name == "make_annotation":
        from verifier_agent.pipelines.annotation import make_annotation
        return make_annotation
    if name == "generate_helper_lemmas":
        from verifier_agent.pipelines.invariant_generation import generate_helper_lemmas
        return generate_helper_lemmas
    if name == "integrate_lemmas":
        from verifier_agent.pipelines.integration import integrate_lemmas
        return integrate_lemmas
    if name == "verify_with_lemmas":
        from verifier_agent.pipelines.whole_process import verify_with_lemmas
        return verify_with_lemmas
    if name == "EntryFn":
        from verifier_agent.pipelines._entry import EntryFn
        return EntryFn
    raise AttributeError(f"module 'verifier_agent' has no attribute {name!r}")

"""Transparent API-equivalent cost estimator (USD per 1M tokens) for local analytics."""

from __future__ import annotations

from .models import TokenUsage

# (substring_match_lower, (input_per_1m, output_per_1m, cache_read_per_1m, cache_write_per_1m))
_MODEL_PRICING: list[tuple[str, tuple[float, float, float, float]]] = [
    ("claude-opus-5", (15.0, 75.0, 1.5, 18.75)),
    ("claude-opus-4", (15.0, 75.0, 1.5, 18.75)),
    ("claude-3-opus", (15.0, 75.0, 1.5, 18.75)),
    ("claude-sonnet-5", (3.0, 15.0, 0.3, 3.75)),
    ("claude-sonnet-4", (3.0, 15.0, 0.3, 3.75)),
    ("claude-3-7-sonnet", (3.0, 15.0, 0.3, 3.75)),
    ("claude-3-5-sonnet", (3.0, 15.0, 0.3, 3.75)),
    ("claude-haiku-4", (1.0, 5.0, 0.1, 1.25)),
    ("claude-3-5-haiku", (0.8, 4.0, 0.08, 1.0)),
    ("gpt-5-mini", (0.25, 2.0, 0.025, 0.25)),
    ("gpt-5", (1.25, 10.0, 0.125, 1.25)),
    ("codex", (1.5, 6.0, 0.375, 1.5)),
    ("o3-mini", (1.1, 4.4, 0.55, 1.1)),
    ("o4-mini", (1.1, 4.4, 0.275, 1.1)),
    ("o3", (2.0, 8.0, 0.5, 2.0)),
    ("gpt-4.1-mini", (0.4, 1.6, 0.1, 0.4)),
    ("gpt-4.1", (2.0, 8.0, 0.5, 2.0)),
    ("gpt-4o-mini", (0.15, 0.6, 0.075, 0.15)),
    ("gpt-4o", (2.5, 10.0, 1.25, 2.5)),
    ("gemini-4", (1.25, 10.0, 0.31, 1.25)),
    ("gemini-3-flash", (0.3, 2.5, 0.075, 0.3)),
    ("gemini-3", (1.25, 10.0, 0.31, 1.25)),
    ("gemini-2.5-pro", (1.25, 10.0, 0.31, 1.25)),
    ("gemini-2.5-flash", (0.3, 2.5, 0.075, 0.3)),
    ("gemini-2.0-flash", (0.1, 0.4, 0.025, 0.1)),
    ("deepseek-r1", (0.55, 2.19, 0.14, 0.55)),
    ("deepseek", (0.27, 1.1, 0.07, 0.27)),
    ("qwen", (0.4, 1.2, 0.1, 0.4)),
    ("kimi", (0.6, 2.5, 0.15, 0.6)),
    ("minimax", (0.3, 1.2, 0.08, 0.3)),
    ("glm", (0.5, 2.0, 0.125, 0.5)),
]

_DEFAULT_PRICING = (2.0, 8.0, 0.25, 2.5)


def get_model_rates(model: str) -> tuple[float, float, float, float]:
    """Return `(input, output, cache_read, cache_write)` USD rates per 1M tokens."""
    m = (model or "").lower()
    for needle, rates in _MODEL_PRICING:
        if needle in m:
            return rates
    return _DEFAULT_PRICING


def estimate_cost_usd(model: str, usage: TokenUsage) -> float:
    """Estimate API-equivalent USD cost for a model + token usage."""
    if usage.total_tokens <= 0:
        return 0.0
    inp_p, out_p, cr_p, cw_p = get_model_rates(model)
    cost = (
        (usage.input_tokens / 1_000_000) * inp_p
        + (usage.output_tokens / 1_000_000) * out_p
        + (usage.cache_read_tokens / 1_000_000) * cr_p
        + (usage.cache_write_tokens / 1_000_000) * cw_p
    )
    return round(cost, 6)


def estimate_cache_savings_usd(model: str, usage: TokenUsage) -> float:
    """Estimate USD saved by prompt cache hits vs paying full uncached input rates."""
    if usage.cache_read_tokens <= 0:
        return 0.0
    inp_p, _, cr_p, _ = get_model_rates(model)
    saved = (usage.cache_read_tokens / 1_000_000) * max(0.0, inp_p - cr_p)
    return round(saved, 6)

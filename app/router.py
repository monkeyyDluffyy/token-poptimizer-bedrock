from __future__ import annotations

from dataclasses import dataclass
from math import ceil
from typing import Dict, Tuple

from app.config import CONFIDENCE_THRESHOLD, MAX_REQUEST_COST_USD, MODEL_REGISTRY, ROUTER_WEIGHTS
from app.models import RoutingFeatures, TaskType


KEYWORDS_BY_TASK: Dict[TaskType, tuple[str, ...]] = {
    "classification": ("classify", "label", "categorize", "category"),
    "extraction": ("extract", "find", "list fields", "entities"),
    "generation": ("write", "generate", "draft", "create"),
    "reasoning": ("why", "prove", "analyze", "compare", "tradeoff", "strategy"),
    "chat": ("hello", "hi", "thanks", "help"),
}


@dataclass
class RouteDecision:
    model_key: str
    confidence: float
    scorecard: Dict[str, float]


def estimate_tokens(text: str) -> int:
    # Practical approximation for English text.
    return max(1, ceil(len(text) / 4))


def detect_task_type(message: str) -> TaskType:
    lower = message.lower()
    for task, words in KEYWORDS_BY_TASK.items():
        if any(w in lower for w in words):
            return task
    if len(message) > 500:
        return "reasoning"
    return "generation"


def detect_risk(message: str) -> str:
    risky = ("legal", "medical", "finance", "diagnosis", "contract", "regulatory")
    return "high" if any(term in message.lower() for term in risky) else "low"


def policy_fit(model_key: str, features: RoutingFeatures) -> float:
    if features.risk_level == "high" and model_key == "small":
        return 0.0
    if features.task_type == "reasoning" and model_key == "small":
        return 0.2
    return 1.0


def quality_pred(model_key: str, features: RoutingFeatures) -> float:
    base = MODEL_REGISTRY[model_key].quality_base
    if features.task_type == "reasoning":
        base *= MODEL_REGISTRY[model_key].reasoning_strength
    if features.quality_tier == "high":
        base += 0.08
    return min(base, 1.0)


def latency_pred(model_key: str, features: RoutingFeatures) -> float:
    lat = MODEL_REGISTRY[model_key].avg_latency_ms
    return min(1.0, lat / max(features.latency_sla_ms, 1))


def cost_pred(model_key: str, features: RoutingFeatures) -> float:
    conf = MODEL_REGISTRY[model_key]
    est_cost = (
        (features.input_tokens + features.context_tokens) / 1000 * conf.cost_per_1k_input
        + features.expected_output_tokens / 1000 * conf.cost_per_1k_output
    )
    return min(1.0, est_cost / MAX_REQUEST_COST_USD)


def should_force_route(features: RoutingFeatures) -> str | None:
    total = features.input_tokens + features.context_tokens
    if features.task_type in {"classification", "extraction"} and total < 400 and features.risk_level == "low":
        return "small"
    if features.task_type == "reasoning" or features.risk_level == "high":
        return "large" if features.quality_tier == "high" else "medium"
    if features.latency_sla_ms < 1000 and features.risk_level == "low":
        return "small"
    return None


def select_model(features: RoutingFeatures) -> RouteDecision:
    forced = should_force_route(features)
    if forced:
        return RouteDecision(model_key=forced, confidence=0.90, scorecard={"forced": 1.0})

    scores: Dict[str, float] = {}
    for key in MODEL_REGISTRY:
        score = (
            ROUTER_WEIGHTS["quality"] * quality_pred(key, features)
            - ROUTER_WEIGHTS["cost"] * cost_pred(key, features)
            - ROUTER_WEIGHTS["latency"] * latency_pred(key, features)
            + ROUTER_WEIGHTS["policy"] * policy_fit(key, features)
        )
        scores[key] = score

    ranked: Tuple[Tuple[str, float], ...] = tuple(sorted(scores.items(), key=lambda kv: kv[1], reverse=True))
    best_key, best_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else best_score
    margin = max(0.0, best_score - second_score)
    confidence = min(0.99, 0.5 + margin)

    if confidence < CONFIDENCE_THRESHOLD and best_key == "small":
        best_key = "medium"

    return RouteDecision(model_key=best_key, confidence=confidence, scorecard=scores)


def escalate(model_key: str) -> str:
    order = ["small", "medium", "large"]
    idx = min(len(order) - 1, order.index(model_key) + 1)
    return order[idx]

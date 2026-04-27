from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass(frozen=True)
class ModelConfig:
    name: str
    size: str
    quality_base: float
    cost_per_1k_input: float
    cost_per_1k_output: float
    avg_latency_ms: int
    reasoning_strength: float


MODEL_REGISTRY: Dict[str, ModelConfig] = {
    "small": ModelConfig(
        name="amazon.nova-micro-v1:0",
        size="small",
        quality_base=0.62,
        cost_per_1k_input=0.00035,
        cost_per_1k_output=0.0014,
        avg_latency_ms=700,
        reasoning_strength=0.45,
    ),
    "medium": ModelConfig(
        name="amazon.nova-lite-v1:0",
        size="medium",
        quality_base=0.78,
        cost_per_1k_input=0.0006,
        cost_per_1k_output=0.0024,
        avg_latency_ms=1300,
        reasoning_strength=0.7,
    ),
    "large": ModelConfig(
        name="amazon.nova-pro-v1:0",
        size="large",
        quality_base=0.9,
        cost_per_1k_input=0.0032,
        cost_per_1k_output=0.0128,
        avg_latency_ms=2600,
        reasoning_strength=0.95,
    ),
}

ROUTER_WEIGHTS = {
    "quality": 0.55,
    "cost": 0.2,
    "latency": 0.2,
    "policy": 0.05,
}

MAX_REQUEST_COST_USD = 0.10
CONFIDENCE_THRESHOLD = 0.60

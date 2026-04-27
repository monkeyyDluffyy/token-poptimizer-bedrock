from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

TaskType = Literal["classification", "extraction", "generation", "reasoning", "chat"]
RiskLevel = Literal["low", "high"]
QualityTier = Literal["low", "medium", "high"]


@dataclass
class ChatRequest:
    session_id: str
    tenant_id: str
    message: str
    quality_tier: QualityTier = "medium"
    latency_sla_ms: int = 3500
    task_type: Optional[TaskType] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RoutingFeatures:
    input_tokens: int
    context_tokens: int
    expected_output_tokens: int
    task_type: TaskType
    risk_level: RiskLevel
    quality_tier: QualityTier
    latency_sla_ms: int
    domain: str = "general"


@dataclass
class ChatResponse:
    answer: str
    model_used: str
    token_usage: Dict[str, int]
    fallback_used: bool
    latency_ms: int
    debug: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MemoryState:
    task_goal: str = ""
    facts: List[str] = field(default_factory=list)
    preferences: List[str] = field(default_factory=list)
    open_questions: List[str] = field(default_factory=list)
    last_model_used: str = ""
    short_history: List[str] = field(default_factory=list)

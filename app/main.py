from __future__ import annotations

import time
from typing import Any, Dict

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.bedrock_client import BedrockClient
from app.config import MODEL_REGISTRY
from app.memory import InMemoryStore, update_state
from app.models import ChatResponse, RoutingFeatures
from app.optimizer import build_prompt, prune_context
from app.router import detect_risk, detect_task_type, estimate_tokens, escalate, select_model

app = FastAPI(title="Bedrock Token Optimizer Middleware", version="0.1.0")
store = InMemoryStore()
bedrock = BedrockClient()


class ChatRequestModel(BaseModel):
    session_id: str
    tenant_id: str
    message: str = Field(min_length=1)
    quality_tier: str = Field(default="medium", pattern="^(low|medium|high)$")
    latency_sla_ms: int = Field(default=3500, ge=500, le=10000)
    task_type: str | None = Field(default=None)
    metadata: Dict[str, Any] = Field(default_factory=dict)


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/chat")
def chat(req: ChatRequestModel) -> ChatResponse:
    start = time.time()

    state = store.load(req.session_id)
    pruned_context = prune_context(state.short_history)
    prompt, input_tokens, context_tokens = build_prompt(req.message, pruned_context, req.quality_tier)

    task_type = req.task_type or detect_task_type(req.message)
    features = RoutingFeatures(
        input_tokens=input_tokens,
        context_tokens=context_tokens,
        expected_output_tokens=120 if req.quality_tier != "high" else 240,
        task_type=task_type,
        risk_level=detect_risk(req.message),
        quality_tier=req.quality_tier,
        latency_sla_ms=req.latency_sla_ms,
        domain=req.metadata.get("domain", "general"),
    )

    decision = select_model(features)
    model_key = decision.model_key
    model_id = MODEL_REGISTRY[model_key].name

    answer = bedrock.invoke(model_id=model_id, prompt=prompt)
    fallback = False

    if len(answer.strip()) < 10 and model_key != "large":
        fallback = True
        model_key = escalate(model_key)
        model_id = MODEL_REGISTRY[model_key].name
        answer = bedrock.invoke(model_id=model_id, prompt=prompt)

    state = update_state(state, req.message, answer, model_id)
    store.persist(req.session_id, state)

    latency_ms = int((time.time() - start) * 1000)
    return ChatResponse(
        answer=answer,
        model_used=model_id,
        token_usage={"input": input_tokens, "output": estimate_tokens(answer)},
        fallback_used=fallback,
        latency_ms=latency_ms,
        debug={"router_confidence": decision.confidence, "scorecard": decision.scorecard},
    )

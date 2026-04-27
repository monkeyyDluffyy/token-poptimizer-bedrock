# Token Prompt Optimizer Middleware for AWS Bedrock

This repository describes a **middleware application** that sits between your customer-facing apps and AWS Bedrock, with goals to:

1. **Reduce token usage** through prompt/context optimization.
2. **Automatically route requests** to the most cost-effective model.
3. **Maintain lightweight memory** per conversation/task.
4. **Dynamically switch models** based on task complexity and constraints.

---

## 1) High-Level Architecture

```text
Client App
   |
   v
API Gateway / Auth
   |
   v
Optimizer Middleware
  ├─ Request Classifier (intent, complexity, risk)
  ├─ Prompt Optimizer (compression + policy templates)
  ├─ Context Memory Manager (short-term + long-term summaries)
  ├─ Model Router (small/medium/large model decision)
  ├─ Guardrails & Validation (safety/compliance checks)
  ├─ Bedrock Invocation Layer (Converse/InvokeModel)
  └─ Telemetry & Cost Analyzer
   |
   v
AWS Bedrock (multiple model endpoints)
```

**Core principle:** clients are not allowed to call Bedrock directly; all calls pass through your optimizer middleware.

---

## 2) Recommended Runtime Components (AWS)

- **Amazon API Gateway**: public API front door.
- **AWS Lambda** or **ECS/Fargate**: middleware compute.
- **Amazon DynamoDB**: conversation state, routing statistics, feature snapshots.
- **Amazon ElastiCache (Redis)**: low-latency short-term context cache.
- **Amazon S3**: long-term conversation summaries/audit logs.
- **CloudWatch + X-Ray**: latency/cost/route observability.
- **Bedrock**: model inference and optional embeddings.

If traffic is high and routing logic is heavy, use ECS/Fargate; if bursty and event-like, start with Lambda.

---

## 3) Prompt/Token Optimization Pipeline

For each request, run this pipeline before model invocation:

1. **Normalize input**
   - Remove duplicate whitespace and boilerplate.
   - Detect language/domain.

2. **Task extraction**
   - Parse explicit goals, constraints, output format, and deadline.

3. **Context pruning**
   - Keep only relevant memory chunks using semantic similarity + recency.
   - Drop stale/irrelevant turns.

4. **Lossy-safe compression**
   - Summarize previous dialogue into structured state:
     - objective
     - decisions made
     - unresolved items
     - user preferences

5. **Prompt templating**
   - Use strict templates by task type (Q&A, generation, extraction, code).
   - Enforce concise output schema where possible (JSON, bullets).

6. **Token budgeter**
   - Estimate token count pre-inference.
   - If budget exceeded, iteratively compress context (least relevant first).

7. **Model routing**
   - Select smallest model that can meet quality/latency constraints.

---

## 4) Lightweight Memory Strategy

Use a 3-layer memory design:

1. **Working Memory (hot, tiny)**
   - Last 2–5 turns only.
   - Stored in Redis with TTL.

2. **Conversation State (compact structured summary)**
   - JSON state object in DynamoDB:
     - `task_goal`
     - `facts`
     - `preferences`
     - `open_questions`
     - `last_model_used`

3. **Long-Term Episodic Memory**
   - Summarized milestones in S3/DynamoDB.
   - Retrieved only when relevant.

### Compression rules

- Prefer **state representation** over raw chat replay.
- Keep numeric facts, names, and decisions verbatim.
- Summarize narrative text aggressively.
- Cap context by a hard token ceiling before every model call.

---

## 5) Automatic Model Selection Algorithm

Use a hybrid approach: **rules first**, then **learned scorer**.

### Step A: Feature extraction

Compute features per request:

- `input_tokens`
- `context_tokens`
- `domain` (general, legal, coding, analytics, etc.)
- `task_type` (classification, extraction, generation, reasoning)
- `expected_output_tokens`
- `latency_sla_ms`
- `quality_tier` (low/medium/high)
- `risk_level` (low/high)

### Step B: Rule-based gating (fast and safe)

Example gates:

- If `task_type in {classification, extraction}` and total tokens < small threshold -> **small model**.
- If high reasoning depth or high-risk domain -> **large model**.
- If latency SLA is strict and risk low -> prefer **small/medium**.

### Step C: Score-based routing

For each candidate model:

`score = w1*quality_pred - w2*cost_pred - w3*latency_pred + w4*policy_fit`

Pick highest score subject to hard constraints:

- latency <= SLA
- risk policy satisfied
- max cost/request not exceeded

### Step D: Confidence fallback

- If router confidence < threshold:
  1. send to medium model first,
  2. auto-escalate to larger model only when quality checks fail.

---

## 6) Practical Routing Heuristics (Initial)

- **Small model**:
  - Short prompts, extraction, tagging, rewriting, summarization of simple text.
- **Medium model**:
  - Standard business assistant tasks, moderate context, multi-step but not deep reasoning.
- **Large model**:
  - Complex reasoning, long-context synthesis, high-stakes responses, ambiguous instructions.

Start conservative: minimize false negatives (underpowered model choice). Then tune with telemetry.

---

## 7) Quality Control & Self-Correction

After model output, run lightweight validation:

- Schema check (if structured output required).
- Hallucination heuristics (unsupported claims count).
- Rule checks (prohibited content, policy violations).

If failed:

1. Repair prompt and retry same model (1 retry max), or
2. Escalate to next-tier model.

This keeps cost low while protecting quality.

---

## 8) Pseudocode (Middleware Flow)

```python
def handle_request(user_req, session_id):
    state = memory.load_state(session_id)

    features = extract_features(user_req, state)
    optimized_prompt, optimized_context = optimize_prompt_and_context(user_req, state, features)

    chosen_model, confidence = router.select_model(features)

    response = bedrock.invoke(chosen_model, optimized_prompt, optimized_context)

    if not quality_guard.passes(response, features):
        if confidence < CONF_MIN:
            chosen_model = router.escalate(chosen_model)
            response = bedrock.invoke(chosen_model, optimized_prompt, optimized_context)

    new_state = memory.update(state, user_req, response)
    memory.persist(session_id, new_state)

    telemetry.record(features, chosen_model, response)
    return response
```

---

## 9) Data You Must Log for Continuous Improvement

Per request, track:

- selected model
- prompt tokens / completion tokens
- latency
- success/failure outcome
- quality proxy score (thumbs-up, auto-check score)
- fallback/escalation count
- cost estimate

Use these logs to retrain routing thresholds weekly.

---

## 10) Rollout Plan

1. **Phase 1 (Rules-only router):** deterministic thresholds + monitoring.
2. **Phase 2 (Hybrid router):** add model scoring from historical metrics.
3. **Phase 3 (Adaptive router):** online threshold tuning with guardrails.

---

## 11) Efficiency Tips

- Cache repeated prompt fragments and system instructions.
- Use strict response length instructions (e.g., “answer in <= N tokens”).
- Convert verbose history into compact state early.
- Use small model for pre-processing (classification/compression), larger model only for final hard tasks.
- Enforce per-tenant token budgets and rate-aware throttling.

---

## 12) Minimal API Contract (Example)

### Request

```json
{
  "session_id": "abc-123",
  "tenant_id": "tenant-42",
  "message": "Summarize this contract and list risks",
  "quality_tier": "high",
  "latency_sla_ms": 3500
}
```

### Response

```json
{
  "answer": "...",
  "model_used": "bedrock-model-x",
  "token_usage": {
    "input": 1240,
    "output": 320
  },
  "fallback_used": false,
  "latency_ms": 2100
}
```

---

## 13) Key Success Metrics

- 25–50% reduction in average input tokens.
- Higher share of traffic served by small/medium models.
- No drop (or improvement) in quality score.
- Lower p95 latency and cost per successful task.

---

This design gives you a practical, production-ready path for a Bedrock middleware that optimizes tokens, stores context lightly, and performs intelligent model switching automatically.

## 14) Working Reference Implementation (This Repo)

This repository now includes a runnable middleware service in `app/`:

- `app/main.py` - FastAPI middleware endpoint (`/v1/chat`) and orchestration flow.
- `app/router.py` - task detection, feature extraction helpers, model selection + escalation.
- `app/optimizer.py` - prompt cleanup, context pruning, and token budget-friendly prompt building.
- `app/memory.py` - lightweight state store abstraction (in-memory; replace with Redis/DynamoDB).
- `app/bedrock_client.py` - Bedrock invoke wrapper with mock mode for local development.

### Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Example request

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H 'content-type: application/json' \
  -d '{
    "session_id":"s-1",
    "tenant_id":"t-1",
    "message":"Extract 5 key obligations from this contract",
    "quality_tier":"medium",
    "latency_sla_ms":3000
  }'
```

Set `MOCK_BEDROCK=false` and configure AWS credentials to call Bedrock directly.

## 15) Execute and Reuse Later

### A) One-time execution now

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

### B) Run as an API server

```bash
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

In another terminal:

```bash
curl -X POST http://localhost:8000/v1/chat \
  -H 'content-type: application/json' \
  -d '{
    "session_id":"s-later-1",
    "tenant_id":"t-later-1",
    "message":"Summarize this policy in 5 bullet points",
    "quality_tier":"medium",
    "latency_sla_ms":3000
  }'
```

### C) Fast repeat commands for later use

```bash
make venv
make install
make test
make run
```

### D) When moving from mock to real Bedrock

By default, `MOCK_BEDROCK=true`. For real Bedrock calls:

```bash
export MOCK_BEDROCK=false
# also configure AWS credentials/region as usual
```

Then run `make run` and invoke `/v1/chat` again.

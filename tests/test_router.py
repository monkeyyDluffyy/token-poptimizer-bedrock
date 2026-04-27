from app.models import RoutingFeatures
from app.router import detect_task_type, select_model


def test_detect_task_type_extraction():
    assert detect_task_type("extract entities from this bill") == "extraction"


def test_small_route_for_simple_low_risk_extraction():
    features = RoutingFeatures(
        input_tokens=120,
        context_tokens=80,
        expected_output_tokens=60,
        task_type="extraction",
        risk_level="low",
        quality_tier="low",
        latency_sla_ms=3000,
    )
    decision = select_model(features)
    assert decision.model_key == "small"


def test_medium_or_large_for_high_risk():
    features = RoutingFeatures(
        input_tokens=150,
        context_tokens=100,
        expected_output_tokens=200,
        task_type="generation",
        risk_level="high",
        quality_tier="high",
        latency_sla_ms=3500,
    )
    decision = select_model(features)
    assert decision.model_key in {"medium", "large"}

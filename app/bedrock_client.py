from __future__ import annotations

import os
from typing import Optional


class BedrockClient:
    """Thin wrapper. Falls back to mock mode when boto3/AWS is unavailable."""

    def __init__(self) -> None:
        self.mock_mode = os.getenv("MOCK_BEDROCK", "true").lower() == "true"

    def invoke(self, model_id: str, prompt: str) -> str:
        if self.mock_mode:
            return f"[MOCK:{model_id}] {prompt[:180]}"

        import boto3  # deferred import

        client = boto3.client("bedrock-runtime")
        response = client.converse(
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
        )
        output = response["output"]["message"]["content"][0]["text"]
        return output

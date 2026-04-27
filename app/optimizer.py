from __future__ import annotations

from typing import List, Tuple

from app.router import estimate_tokens


def prune_context(history: List[str], max_tokens: int = 600) -> List[str]:
    kept: List[str] = []
    running = 0
    for msg in reversed(history):
        t = estimate_tokens(msg)
        if running + t > max_tokens:
            break
        kept.append(msg)
        running += t
    return list(reversed(kept))


def compress_instruction(message: str) -> str:
    clean = " ".join(message.split())
    return clean[:2000]


def build_prompt(message: str, context: List[str], quality_tier: str) -> Tuple[str, int, int]:
    context_block = "\n".join(context)
    style = {
        "low": "Answer in <= 80 tokens.",
        "medium": "Answer in <= 180 tokens.",
        "high": "Answer in <= 300 tokens with clear reasoning.",
    }[quality_tier]
    prompt = (
        "You are an efficient assistant. Use only relevant context. "
        + style
        + "\n\nContext:\n"
        + (context_block or "(none)")
        + "\n\nUser Request:\n"
        + compress_instruction(message)
    )
    return prompt, estimate_tokens(prompt), estimate_tokens(context_block)

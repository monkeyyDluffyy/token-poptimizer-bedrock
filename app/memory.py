from __future__ import annotations

from collections import defaultdict
from typing import Dict

from app.models import MemoryState


class InMemoryStore:
    """Replace with Redis + DynamoDB in production."""

    def __init__(self) -> None:
        self._sessions: Dict[str, MemoryState] = defaultdict(MemoryState)

    def load(self, session_id: str) -> MemoryState:
        return self._sessions[session_id]

    def persist(self, session_id: str, state: MemoryState) -> None:
        self._sessions[session_id] = state


def update_state(state: MemoryState, user_message: str, answer: str, model_used: str) -> MemoryState:
    state.short_history = (state.short_history + [f"U:{user_message}", f"A:{answer}"])[-6:]
    if len(user_message) < 140:
        state.open_questions = (state.open_questions + [user_message])[-5:]
    state.last_model_used = model_used
    return state

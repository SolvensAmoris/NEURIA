"""Small deterministic gates for the VOTE/QC/COMMIT and PENDING contracts."""
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class GateState(str, Enum):
    PENDING = "PENDING"
    ALLOW = "ALLOW"
    DENY = "DENY"
    EXPIRED = "EXPIRED"


@dataclass(frozen=True)
class Vote:
    actor_id: str
    value: str


class ExecutionGate:
    def __init__(self, required_votes: int = 2):
        if required_votes < 1:
            raise ValueError("required_votes must be positive")
        self.required_votes = required_votes

    @staticmethod
    def validate_vote(actor_id: Optional[str], value: str) -> Optional[Vote]:
        if not actor_id or value not in {"YES", "NO"}:
            return None
        return Vote(actor_id, value)

    def may_commit(self, votes: list[Vote], qc_passed: bool, commit_authorized: bool) -> bool:
        unique = {v.actor_id: v for v in votes if v.actor_id and v.value == "YES"}
        return len(unique) >= self.required_votes and qc_passed and commit_authorized

    @staticmethod
    def resolve_pending(state: GateState, now: float, deadline: Optional[float]) -> GateState:
        if state is not GateState.PENDING:
            return state
        if deadline is not None and now >= deadline:
            return GateState.EXPIRED
        return GateState.PENDING

    @staticmethod
    def may_execute(state: GateState) -> bool:
        return state is GateState.ALLOW

"""ActionGuard (ADR-010): what an agent may do. Anything not on its list is refused, logged and the output is rejected.

Actions: read_pool, read_features, read_versions, read_availability, write_pool, write_plan, publish:<topic>.
The three actions that could touch a guest or a booking are on NO list: the only way from an AI result to a booking
is a human approval row.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

FORBIDDEN = {"confirm_booking", "change_availability", "send_message"}

ALLOWED: dict[str, frozenset[str]] = {
    "parser": frozenset({"read_pool", "write_pool", "publish:ai.requests"}),
    "matcher": frozenset({"read_pool", "read_features", "read_versions", "read_debate_messages", "publish:debate.round.0",
                          "publish:debate.round.2"}),
    "risk": frozenset({"read_pool", "read_features", "read_debate_messages", "publish:debate.round.0",
                       "publish:debate.round.2"}),
    "value": frozenset({"read_pool", "read_features", "read_versions", "read_debate_messages", "publish:debate.round.0",
                        "publish:debate.round.2"}),
    "auditor": frozenset({"read_pool", "read_features", "read_debate_messages", "publish:debate.round.2"}),
    "chair": frozenset({"read_pool", "read_features", "read_debate_messages", "read_availability", "write_plan",
                        "publish:debate.round.1", "publish:ai.results"}),
    "explainer": frozenset({"read_pool", "read_features", "read_debate_messages", "publish:ai.results"}),
}


class ActionNotPermitted(Exception):
    def __init__(self, agent: str, action: str):
        kind = "is forbidden for every agent" if action in FORBIDDEN else "is not on its allow-list"
        super().__init__(f"{agent} may not {action}: it {kind}")
        self.agent, self.action = agent, action


class ActionGuard:
    def __init__(self, agent: str, log: Callable[..., Any] | None = None):
        self.agent, self._log = agent, log

    def check(self, action: str) -> None:
        """Return quietly if allowed. Otherwise log it and raise ActionNotPermitted (an unknown agent can do nothing)."""
        if action in FORBIDDEN or action not in ALLOWED.get(self.agent, frozenset()):
            if self._log:
                self._log(agent=self.agent, action=action, status="ACTION_REFUSED")
            raise ActionNotPermitted(self.agent, action)

    def publish(self, topic: str) -> None:
        self.check(f"publish:{topic}")

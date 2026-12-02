"""Shared LangGraph state for the EarthPulse multi-agent workflow."""

from __future__ import annotations

import operator
from typing import Any, Dict, List, Optional, TypedDict

try:
    from typing import Annotated
except ImportError:  # pragma: no cover
    from typing_extensions import Annotated

AGENTS = ("satellite", "prediction", "rl", "research")


def merge_dicts(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(a or {})
    out.update(b or {})
    return out


class AgentState(TypedDict, total=False):
    # input
    question: str
    language: str                     # "en" | "bn" | "banglish"
    context: Optional[Dict[str, Any]]  # viewport from the 3D globe
    model: Optional[str]
    # supervisor output
    plan: List[str]
    plan_reason: str
    region_name: Optional[str]
    bbox: Optional[Dict[str, float]]
    cursor: int
    # agent outputs (merged across nodes)
    evidence: Annotated[Dict[str, Any], merge_dicts]
    citations: Annotated[List[Dict[str, Any]], operator.add]
    map_markers: Annotated[List[Dict[str, Any]], operator.add]
    trace: Annotated[List[Dict[str, Any]], operator.add]
    errors: Annotated[List[str], operator.add]
    # final
    answer: str
    action: Optional[Dict[str, Any]]
    charts: List[Dict[str, Any]]
    llm_used: bool

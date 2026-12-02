"""
LangGraph workflow:

    START -> supervisor --(route)--> satellite / prediction / rl / research --(route)--> ... -> report -> END

The supervisor writes an ordered plan; after each specialist the router sends the
state to the next planned agent, and finally to the report agent.

If langgraph is not installed, an equivalent sequential executor runs the same
node functions so the API keeps working.
"""

from __future__ import annotations

import time
import uuid
from collections import deque
from typing import Any, Dict, List, Optional

from .nodes import next_agent, prediction_agent, report_agent, research_agent, rl_agent, satellite_agent, supervisor
from .state import AgentState

try:
    from langgraph.graph import END, START, StateGraph
    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False

NODES = {
    "supervisor": supervisor,
    "satellite": satellite_agent,
    "prediction": prediction_agent,
    "rl": rl_agent,
    "research": research_agent,
    "report": report_agent,
}
ROUTE_MAP = {k: k for k in ("satellite", "prediction", "rl", "research", "report")}

MERMAID = """graph TD
    START([User question]) --> supervisor[Supervisor Agent<br/>routing + region]
    supervisor -.-> satellite[Satellite Agent<br/>MODIS/VIIRS, harmonization, calendar]
    supervisor -.-> prediction[Prediction Agent<br/>risk zones, anomalies, GRU forecast, RF classes]
    supervisor -.-> rl[RL Decision Agent<br/>DQN / PPO vs baselines]
    supervisor -.-> research[Research Agent<br/>NASA docs RAG]
    satellite -.-> prediction
    satellite -.-> rl
    satellite -.-> research
    prediction -.-> rl
    prediction -.-> research
    rl -.-> research
    satellite -.-> report
    prediction -.-> report
    rl -.-> report
    research -.-> report
    supervisor -.-> report[Report Agent<br/>grounded answer, map, charts]
    report --> END([Response])"""


def build_graph():
    if not HAS_LANGGRAPH:
        return None
    g = StateGraph(AgentState)
    for name, fn in NODES.items():
        g.add_node(name, fn)
    g.add_edge(START, "supervisor")
    for name in ("supervisor", "satellite", "prediction", "rl", "research"):
        g.add_conditional_edges(name, next_agent, ROUTE_MAP)
    g.add_edge("report", END)
    return g.compile()


class AgentRuntime:
    def __init__(self):
        self.graph = build_graph()
        self.recent: deque = deque(maxlen=50)

    @property
    def engine(self) -> str:
        return "langgraph" if self.graph is not None else "sequential-fallback"

    def run(self, question: str, context: Optional[Dict[str, Any]] = None, model: Optional[str] = None,
            language: Optional[str] = None) -> Dict[str, Any]:
        from ..chat.copilot_service import detect_language_mode

        run_id = str(uuid.uuid4())
        init: AgentState = {
            "question": question, "context": context, "model": model,
            "language": language or detect_language_mode(question),
            "evidence": {}, "citations": [], "map_markers": [], "trace": [], "errors": [],
        }
        t0 = time.time()
        if self.graph is not None:
            final = self.graph.invoke(init, config={"run_name": "EarthPulse multi-agent", "tags": ["earthpulse", "agents"],
                                                    "metadata": {"run_id": run_id}, "recursion_limit": 20})
        else:
            final = self._sequential(init)
        elapsed = round((time.time() - t0) * 1000, 1)
        record = {
            "run_id": run_id, "question": question, "plan": final.get("plan"), "plan_reason": final.get("plan_reason"),
            "region": final.get("region_name"), "trace": final.get("trace"), "errors": final.get("errors"),
            "llm_used": final.get("llm_used", False), "total_ms": elapsed, "engine": self.engine,
            "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        self.recent.appendleft(record)
        return {
            "answer": final.get("answer", ""),
            "reply": final.get("answer", ""),
            "action": final.get("action"),
            "charts": final.get("charts", []),
            "map_markers": final.get("map_markers", []),
            "sources": final.get("citations", []),
            "evidence": final.get("evidence", {}),
            "metadata": {**record, "intent": "multi_agent", "latencyMs": elapsed,
                         "modelUsed": "LangGraph · " + " → ".join((final.get("plan") or []) + ["report"])
                                      + (" · LLM" if final.get("llm_used") else " · tools-only")},
            "traceId": run_id,
        }

    def _sequential(self, state: AgentState) -> AgentState:
        def merge(st, upd):
            for k, v in upd.items():
                if k in ("citations", "map_markers", "trace", "errors"):
                    st[k] = st.get(k, []) + v
                elif k == "evidence":
                    st[k] = {**st.get(k, {}), **v}
                else:
                    st[k] = v
        merge(state, supervisor(state))
        for _ in range(8):
            nxt = next_agent(state)
            merge(state, NODES[nxt](state))
            if nxt == "report":
                break
        return state

    def describe(self) -> Dict[str, Any]:
        from .llm import llm_status
        from .tools import describe_tools
        import os
        return {
            "engine": self.engine,
            "nodes": list(NODES),
            "mermaid": MERMAID,
            "tools": describe_tools(),
            "llm": llm_status(),
            "langsmith_tracing": bool(os.getenv("LANGSMITH_API_KEY", "").strip()
                                      and not os.getenv("LANGSMITH_API_KEY", "").startswith("your_")
                                      and os.getenv("LANGSMITH_TRACING", "true").lower() in ("1", "true", "yes")),
        }


agent_runtime = AgentRuntime()

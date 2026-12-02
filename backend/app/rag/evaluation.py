"""
RAG retrieval evaluation.

A fixed question set (English, Bangla and Banglish) with the knowledge-base
document that should answer each question. Reports hit@1, hit@3, mean
reciprocal rank and the share of questions that receive a cited answer, plus
that out-of-scope questions are refused.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .hybrid import hybrid_retriever

EVAL_SET: List[Dict[str, str]] = [
    {"q": "What is fire radiative power?", "doc": "Fire Remote Sensing Glossary"},
    {"q": "How is FRP converted to biomass burned?", "doc": "NASA FIRMS and Fire Radiative Power"},
    {"q": "What is the spatial resolution of VIIRS active fire pixels?", "doc": "VIIRS"},
    {"q": "Which satellites carry MODIS?", "doc": "MODIS"},
    {"q": "Why can't raw MODIS and VIIRS counts be summed?", "doc": "Harmonization"},
    {"q": "Why does EarthPulse use a 120 minute matching window?", "doc": "Footprint-Aware MODIS-VIIRS Matcher"},
    {"q": "How are VIIRS pixels linked to a MODIS pixel?", "doc": "Footprint-Aware MODIS-VIIRS Matcher"},
    {"q": "What is the difference between burned area and active fire products?", "doc": "Burned Area"},
    {"q": "What does MCD64A1 provide?", "doc": "MCD64A1"},
    {"q": "Tell me about the NOAA-21 VIIRS active fire product", "doc": "VJ214IMG"},
    {"q": "How does H3 hexagonal indexing help fire analysis?", "doc": "H3"},
    {"q": "What is spatial block holdout and why use it?", "doc": "Spatial Block Holdout"},
    {"q": "Why is PR-AUC better than ROC-AUC for rare fires?", "doc": "PR-AUC"},
    {"q": "How do the DQN and PPO agents compare with the baselines?", "doc": "Reinforcement Learning for Fire Response"},
    {"q": "What reward function does the response allocation environment use?", "doc": "Reinforcement Learning for Fire Response"},
    {"q": "How accurate is the Random Forest hotspot classifier?", "doc": "Machine Learning Models"},
    {"q": "Is the risk index a probability of new fires?", "doc": "Machine Learning Models"},
    {"q": "How does PulseAI decide which agent answers a question?", "doc": "PulseAI"},
    {"q": "When are FIRMS near real time records replaced by standard products?", "doc": "Near-Real-Time"},
    {"q": "What are the overpass times of Terra and Aqua?", "doc": "Terra"},
    {"q": "Why does crop residue burning happen in Bangladesh?", "doc": "Bangladesh"},
    {"q": "হটস্পট কী?", "doc": "Glossary"},
    {"q": "MODIS আর VIIRS এর পার্থক্য কী?", "doc": "VIIRS"},
    {"q": "FRP ki?", "doc": "Glossary"},
    {"q": "Sundarbans e agun keno hoy?", "doc": "Bangladesh"},
]

OUT_OF_SCOPE = ["What is the price of bitcoin?", "Who won the football world cup?", "Give me a pasta recipe"]


def _match(hit: Dict[str, Any], expected: str) -> bool:
    e = expected.lower()
    return e in hit["title"].lower() or e in hit.get("section", "").lower()


def evaluate(k: int = 3) -> Dict[str, Any]:
    hybrid_retriever.build()
    rows, rr, h1, hk, answered = [], [], 0, 0, 0
    for item in EVAL_SET:
        hits = hybrid_retriever.search(item["q"], top_k=10)
        rank = next((i + 1 for i, h in enumerate(hits) if _match(h, item["doc"])), None)
        ans = hybrid_retriever.answer(item["q"])
        if ans["answer"]:
            answered += 1
        rr.append(1.0 / rank if rank else 0.0)
        h1 += rank == 1
        hk += bool(rank and rank <= k)
        rows.append({"question": item["q"], "expected": item["doc"], "rank": rank,
                     "top": hits[0]["title"] if hits else None, "answered": bool(ans["answer"])})
    refused = sum(1 for q in OUT_OF_SCOPE if not hybrid_retriever.answer(q)["answer"])
    n = len(EVAL_SET)
    return {
        "questions": n,
        "hit@1": round(h1 / n, 3),
        f"hit@{k}": round(hk / n, 3),
        "mrr": round(sum(rr) / n, 3),
        "answer_rate": round(answered / n, 3),
        "out_of_scope_refusal_rate": round(refused / len(OUT_OF_SCOPE), 3),
        "index": hybrid_retriever.stats(),
        "rows": rows,
    }

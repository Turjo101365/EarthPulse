"""Copilot chat and knowledge search."""

import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ...db import db_manager
from ...spatial_index import spatial_index
from ..chat import copilot_service

router = APIRouter()


class ChatMessagePayload(BaseModel):
    message: str
    conversationId: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    history: Optional[List[Dict[str, str]]] = None
    viewport: Optional[Dict[str, Any]] = None
    provider: Optional[str] = None
    api_key: Optional[str] = None
    model: Optional[str] = None


@router.post("/api/chat")
def chat_with_copilot(payload: ChatMessagePayload):
    """
    Primary PulseAI endpoint. A smart router sends each question to the engine
    that answers it best:
      - copilot: greetings, web search, science/documentation questions (RAG)
      - navigate: "fly to <region>" with a one-line live summary
      - agent: live-data questions (counts, regions, risk, comparisons, anomalies,
        forecasts, response plans) via the LangGraph multi-agent workflow
    Runs in FastAPI's threadpool because the engines are CPU-bound.
    """
    if not payload.message or not payload.message.strip():
        raise HTTPException(status_code=400, detail="User message cannot be empty.")

    from ..chat.smart_router import decide, navigate_response
    from ..chat.copilot_service import detect_language_mode
    ctx = payload.context or payload.viewport
    decision = decide(payload.message, ctx)
    language = detect_language_mode(payload.message)

    if decision["route"] == "navigate":
        response = navigate_response(payload.message, decision["region"], decision["bbox"], language)
    elif decision["route"] == "agent":
        from ..agents import agent_runtime
        response = agent_runtime.run(payload.message, context=ctx, model=payload.model, language=language)
    else:
        response = copilot_service.query(
            message=payload.message,
            conversation_id=payload.conversationId,
            context=ctx,
            model_override=payload.model
        )
    response.setdefault("metadata", {})
    if isinstance(response["metadata"], dict):
        response["metadata"]["route"] = decision["route"]
        response["metadata"].setdefault("intent", decision["intent"])
    # Ensure backward compatibility for frontend checks
    response["reply"] = response["answer"]
    return response


@router.get("/api/chat/history/{conversation_id}")
async def get_chat_history_endpoint(conversation_id: str):
    """Retrieves session message history from database."""
    messages = db_manager.get_conversation_history(conversation_id)
    return {"conversationId": conversation_id, "messages": messages}


@router.delete("/api/chat/history/{conversation_id}")
async def clear_chat_history_endpoint(conversation_id: str):
    """Clears message history for a conversation session."""
    db_manager.clear_conversation_history(conversation_id)
    return {"status": "cleared", "conversationId": conversation_id}


@router.post("/api/rag/ingest")
async def trigger_rag_ingestion_endpoint():
    """Triggers on-demand re-ingestion of the knowledge base into PostgreSQL."""
    from ..rag.ingest import ingestion_pipeline
    result = ingestion_pipeline.ingest_all_knowledge()
    return result


@router.get("/api/chat/suggestions")
async def get_chat_suggestions():
    """
    Returns dynamic prompt suggestions tailored to current active fire hotspots.
    """
    hotspots = spatial_index.hotspots
    top_frp = 0.0
    if hotspots:
        top_frp = max(h.get("harmonized_frp", 0.0) for h in hotspots)
    
    suggestions = [
        {"icon": "🔥", "label": "Global Fire Status", "prompt": "What is the global wildfire summary right now?"},
        {"icon": "🎯", "label": f"Peak Fire ({top_frp:.0f} MW)", "prompt": "Show me the highest FRP fire hotspot globally"},
        {"icon": "⚡", "label": "Ridge Crisis Scenario", "prompt": "Run the mountain ridge wildfire crisis scenario"},
        {"icon": "🛰️", "label": "MODIS vs VIIRS RAG", "prompt": "Explain the difference between MODIS and VIIRS sensor resolution and why we harmonize them"},
        {"icon": "🇧🇩", "label": "Bangladesh Telemetry", "prompt": "বাংলাদেশে আগুনের অবস্থা কী এবং সুন্দরবন সুরক্ষিত আছে কি?"},
        {"icon": "🌐", "label": "Web Search News", "prompt": "Search web for latest NASA wildfire news"},
        {"icon": "🌲", "label": "PPO RL Tactics", "prompt": "How does the PPO agent allocate Air Tankers and cut firelines?"},
    ]
    return {"suggestions": suggestions}


@router.get("/api/chat/status")
async def get_chat_status():
    """
    Reports AI Copilot status, active providers, RAG corpus size, and LangSmith observability.
    """
    from ..db.postgres import db_manager as pg_db
    return {
        "status": "ONLINE",
        "rag_documents_indexed": pg_db.get_document_count(),
        "vector_database": "PostgreSQL + pgvector (1536-dim)" if pg_db.vector_enabled else "SQLite Fallback",
        "providers": {
            "openai": {"available": bool(os.getenv("OPENAI_API_KEY")), "description": "OpenAI GPT-4o-mini & Text-Embedding-3-Small"},
            "rag_grounded": {"available": True, "description": "Grounded Multi-Sensor Domain RAG Engine"}
        },
        "langsmith_tracing": os.getenv("LANGSMITH_TRACING", "false").lower() == "true",
        "supported_languages": ["en", "bn", "banglish"]
    }


@router.get("/api/rag/search")
async def search_rag_knowledge(
    q: str = Query(..., min_length=2, description="Search query across remote sensing knowledge base"),
    top_k: int = Query(5, ge=1, le=10, description="Number of knowledge chunks to retrieve")
):
    """
    Direct RAG knowledge base search endpoint using pgvector cosine similarity.
    Retrieves vectorized documentation chunks on NASA FIRMS, ML spatial splits, and sensor specs.
    """
    from ..rag.rag_service import rag_service
    chunks = rag_service.retrieve_relevant_documents(query=q, top_k=top_k)
    return {
        "query": q,
        "count": len(chunks),
        "chunks": chunks
    }

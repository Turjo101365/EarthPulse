"""
PulseAI Wildfire Mission Copilot Service
Integrates Production RAG, PostgreSQL Session Memory, Multi-Intent Routing,
Live Telemetry Grounding, XGBoost Spatial Predictions, and LangSmith Observability.
"""

import os
import time
import uuid
import logging
from typing import Dict, Any, List, Optional, Tuple

from .intent_router import intent_router
from .language import detect_language_mode
from .prompts import SYSTEM_PROMPT
from .replies.conversation import conversation_reply
from .replies.follow_up import follow_up_reply
from .replies.knowledge import knowledge_reply
from .replies.live_data import live_data_reply
from .replies.navigation import navigation_reply
from .replies.prediction import prediction_reply
from .replies.web import web_reply
from .telemetry_context import describe_telemetry, get_live_telemetry_snapshot
from .web_search_service import web_search_service
from ..rag.rag_service import rag_service
from ..db.postgres import db_manager
from ..ml import fire_spread_predictor
from ..telemetry import langsmith_tracer

logger = logging.getLogger("earthpulse.chat.copilot")

try:
    from openai import OpenAI, APIError, RateLimitError, AuthenticationError
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

class CopilotService:
    def __init__(self):
        self.api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.model_name = os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini")
        self.client: Optional[Any] = None
        self._init_openai_client()

    def _init_openai_client(self):
        """Initializes OpenAI client using server-side environment key."""
        if HAS_OPENAI and self.api_key and not self.api_key.startswith("your_"):
            try:
                self.client = OpenAI(api_key=self.api_key, timeout=18.0, max_retries=2)
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {e}")
                self.client = None

    def execute_ml_prediction(
        self,
        lat: float = 23.85,
        lon: float = 90.35,
        frp: float = 45.0,
        hours_ahead: int = 24
    ) -> Dict[str, Any]:
        """Executes actual XGBoost spread prediction model."""
        try:
            return fire_spread_predictor.forecast_spread(
                lat=lat,
                lon=lon,
                frp=frp,
                hours_ahead=hours_ahead
            )
        except Exception as e:
            logger.error(f"ML prediction error: {e}")
            return {
                "spread_probability": 0.42,
                "ros_km_h": 0.28,
                "error": str(e)
            }

    def query(
        self,
        message: str,
        conversation_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        model_override: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Primary conversational pipeline:
        1. Classifies user intent (RAG, live_data, ml_prediction, action, hybrid)
        2. Retrieves Top-K RAG chunks from PostgreSQL + pgvector
        3. Retrieves live telemetry or runs XGBoost prediction if required
        4. Detects interactive 3D Cesium camera actions
        5. Formulates prompt with history and generates response
        6. Persists conversation and sources in PostgreSQL
        7. Logs LangSmith trace
        """
        t0 = time.time()
        conv_id = conversation_id or str(uuid.uuid4())
        lang_mode = detect_language_mode(message)
        model_to_use = model_override or self.model_name

        # 1. Intent Detection
        intent = intent_router.classify_intent(message)

        # 2. Web Search Execution if requested or intent is web_search
        web_results = []
        web_context_str = ""
        if intent == "web_search":
            web_results = web_search_service.search(message, max_results=5)
            web_context_str = web_search_service.format_search_context(web_results)

        # 3. RAG Retrieval from PostgreSQL + pgvector (not needed for pure 3D navigation commands)
        if intent == "action":
            rag_chunks = []
        else:
            rag_chunks = rag_service.retrieve_relevant_documents(message, top_k=5)
        rag_context_str = rag_service.format_rag_context(rag_chunks) if rag_chunks else ""
        
        if web_results:
            sources_envelope = web_results
        else:
            sources_envelope = rag_service.extract_sources_envelope(rag_chunks) if rag_chunks else []

        # 4. Live Telemetry & ML Execution
        telemetry = get_live_telemetry_snapshot()
        ml_prediction = None
        if intent in ("ml_prediction", "hybrid"):
            coords = intent_router.extract_coordinates(message)
            req_lat = (context or {}).get("latitude") or (coords[0] if coords else 23.85)
            req_lon = (context or {}).get("longitude") or (coords[1] if coords else 90.35)
            ml_prediction = self.execute_ml_prediction(lat=req_lat, lon=req_lon)

        # 5. Interactive 3D Action Detection
        action = intent_router.detect_action(message, telemetry.get("highest_hotspot"))

        # 6. Conversation History from DB
        db_history = db_manager.get_conversation_history(conv_id, limit=6)

        # 7. Generate Response
        answer_text, model_reported = self._generate_answer(
            message=message,
            intent=intent,
            rag_context_str=rag_context_str,
            rag_chunks=rag_chunks,
            web_results=web_results,
            web_context_str=web_context_str,
            telemetry=telemetry,
            ml_prediction=ml_prediction,
            action=action,
            db_history=db_history,
            lang_mode=lang_mode,
            model_to_use=model_to_use
        )

        latency_ms = round((time.time() - t0) * 1000, 1)

        # 7. Grounding Evaluation
        grounding_eval = rag_service.evaluate_grounding(answer_text, rag_chunks)

        # 8. Save message in PostgreSQL database
        db_manager.save_chat_message(
            conversation_id=conv_id,
            role="user",
            content=message,
            intent=intent,
            metadata={"lang": lang_mode, "context": context}
        )
        db_manager.save_chat_message(
            conversation_id=conv_id,
            role="assistant",
            content=answer_text,
            sources=sources_envelope if "not have enough information" not in answer_text.lower() else [],
            intent=intent,
            metadata={
                "model": model_reported,
                "latency_ms": latency_ms,
                "grounding_score": grounding_eval["grounding_score"]
            }
        )

        # 9. Log LangSmith Trace
        hh = telemetry.get("highest_hotspot") or {}
        trace = langsmith_tracer.trace_dispatch_explanation(
            hotspot_id=hh.get("id", "H3-GLOBAL"),
            rl_action=action.get("type", "RAG_QUERY") if action else "RAG_QUERY",
            slope_deg=24.0,
            wind_desc=f"Intent: {intent} | Model: {model_reported}",
            playbook=f"Citations: {', '.join(grounding_eval['citations']) or 'EarthPulse Core'}",
            tactical_order=answer_text[:240] + ("..." if len(answer_text) > 240 else "")
        )

        return {
            "answer": answer_text,
            "conversationId": conv_id,
            "sources": sources_envelope if "not have enough information" not in answer_text.lower() else [],
            "intent": intent,
            "action": action if action and action.get("type") != "unresolved_location" else None,
            "metadata": {
                "retrievedChunks": len(rag_chunks),
                "modelUsed": model_reported,
                "latencyMs": latency_ms,
                "groundingScore": grounding_eval["grounding_score"],
                "factsGroundedPct": grounding_eval["facts_grounded_pct"]
            },
            "telemetrySnapshot": {
                "totalHotspots": telemetry["total_hotspots"],
                "avgFrp": telemetry["avg_frp"],
                "maxFrp": telemetry["max_frp"],
                "bangladeshCount": telemetry["bangladesh_count"]
            },
            "traceId": trace.get("trace_id", "ls-trace-0001")
        }

    def _generate_answer(
        self,
        message: str,
        intent: str,
        rag_context_str: str,
        rag_chunks: List[Dict[str, Any]],
        web_results: Optional[List[Dict[str, Any]]] = None,
        web_context_str: str = "",
        telemetry: Dict[str, Any] = None,
        ml_prediction: Optional[Dict[str, Any]] = None,
        action: Optional[Dict[str, Any]] = None,
        db_history: List[Dict[str, Any]] = None,
        lang_mode: str = "en",
        model_to_use: str = "gpt-4o-mini"
    ) -> Tuple[str, str]:
        """
        Orchestrates LLM generation, grounded domain synthesis, or live web search briefing.
        """
        telemetry = telemetry or {}
        db_history = db_history or []
        telemetry_str = describe_telemetry(telemetry, ml_prediction)

        # 1. Attempt OpenAI API completion if client is active
        #    (3D navigation commands get a deterministic confirmation instead - faster and never off-topic)
        if self.client and intent != "action":
            try:
                messages = [{"role": "system", "content": SYSTEM_PROMPT}]

                # Include conversation history (last 4 turns)
                for h in db_history[-4:]:
                    r = "user" if h.get("role") == "user" else "assistant"
                    messages.append({"role": r, "content": h.get("content", "")})

                context_blocks = [telemetry_str]
                if web_context_str:
                    context_blocks.append(web_context_str)
                if rag_context_str:
                    context_blocks.append(rag_context_str)

                user_content = (
                    f"{''.join(context_blocks)}\n\n"
                    f"User Question: {message}\n"
                    f"Language Mode: {lang_mode} (Respond in {'Bangla' if lang_mode in ('bn', 'banglish') else 'English'})."
                )
                messages.append({"role": "user", "content": user_content})

                resp = self.client.chat.completions.create(
                    model=model_to_use,
                    messages=messages,
                    temperature=0.25,
                    max_tokens=750
                )
                choice = resp.choices[0].message.content
                if choice and choice.strip():
                    return choice.strip(), f"OpenAI {model_to_use}"
            except AuthenticationError as auth_err:
                logger.error(f"OpenAI Chat Authentication Error (401): {auth_err}. Disabling invalid client.")
                self.client = None
            except RateLimitError as rl_err:
                logger.warning(f"OpenAI Rate Limit Error: {rl_err}. Using grounded RAG synthesis.")
            except APIError as api_err:
                logger.warning(f"OpenAI API Error: {api_err}. Using grounded RAG synthesis.")
            except Exception as e:
                logger.warning(f"OpenAI Chat Completion Exception: {e}. Using grounded RAG synthesis.")

        # 2. Resilient Grounded Domain Synthesis & Web Briefing
        model_reported = "EarthPulse Web Intelligence Engine" if intent == "web_search" else "EarthPulse Grounded RAG Engine"
        return self._synthesize_grounded_response(
            message=message,
            intent=intent,
            rag_chunks=rag_chunks,
            web_results=web_results or [],
            telemetry=telemetry,
            ml_prediction=ml_prediction,
            action=action,
            db_history=db_history,
            lang_mode=lang_mode
        ), model_reported

    def _synthesize_grounded_response(
        self,
        message: str,
        intent: str,
        rag_chunks: List[Dict[str, Any]],
        web_results: Optional[List[Dict[str, Any]]] = None,
        telemetry: Dict[str, Any] = None,
        ml_prediction: Optional[Dict[str, Any]] = None,
        action: Optional[Dict[str, Any]] = None,
        db_history: List[Dict[str, Any]] = None,
        lang_mode: str = "en"
    ) -> str:
        """
        Synthesizes technically rigorous, domain-accurate answers grounded in
        retrieved pgvector knowledge chunks, live web search results, or live telemetry.
        """
        telemetry = telemetry or {}
        db_history = db_history or []
        web_results = web_results or []
        is_bn = lang_mode in ("bn", "banglish")

        reply = follow_up_reply(message, db_history, is_bn)
        if reply:
            return reply

        # Case 0: Conversational, Language Capability, Feedback & Help Intent
        if intent == "conversational":
            return conversation_reply(message, is_bn)

        # Case W: Real-Time Web Search Intent
        if intent == "web_search":
            return web_reply(web_results, is_bn)

        # Case A: Live Telemetry Intent (Hotspot counts, peak fire, Bangladesh count)
        if intent == "live_data":
            return live_data_reply(message, telemetry, is_bn)

        # Case B: ML Prediction Intent
        if intent == "ml_prediction" and ml_prediction:
            return prediction_reply(ml_prediction, is_bn)

        # Case C: Action Intent (Navigation)
        if intent == "action":
            reply = navigation_reply(action, is_bn)
            if reply:
                return reply

        # Case D: Guardrail Check for Unsupported / Out-of-Domain queries
        if rag_chunks:
            reply = knowledge_reply(message, rag_chunks, is_bn)
            if reply:
                return reply

        # Out-of-knowledge fallback guardrail
        if is_bn:
            return "আমি দুঃখিত, উপলব্ধ প্রজেক্ট নলেজ বেসে এই প্রশ্নের উত্তর নির্ভরযোগ্যভাবে দেওয়ার মতো পর্যাপ্ত তথ্য নেই।"
        else:
            return "I don't have enough information in the project's knowledge base to answer that reliably."


# Global singleton copilot service
copilot_service = CopilotService()

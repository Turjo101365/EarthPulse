---
source: EarthPulse engineering notes (backend/app/agents, backend/app/chat)
title: PulseAI Assistant and the LangGraph Multi-Agent Workflow
category: agentic_ai
date: 2026-12-02
---

# PulseAI Assistant and the LangGraph Multi-Agent Workflow

## How a question is routed
PulseAI sends each question to the engine that answers it best. Greetings, web news searches and science or documentation questions go to the retrieval-augmented copilot. Questions about live data, such as counts in a country, risk zones, comparisons of MODIS and VIIRS, unusual activity, forecasts or response plans, go to the LangGraph multi-agent workflow. Navigation commands such as fly to a region move the 3D globe immediately and add a one-line live summary. Bangla and Banglish questions are understood and answered in Bangla.

## The agents
A supervisor agent decides which specialists are needed and resolves the region. The satellite agent reports MODIS and VIIRS detections, harmonized events, sensor comparison and the fire activity calendar. The prediction agent reports activity risk zones, Isolation Forest anomalies, the 24-hour forecast, hotspot classes and NASA POWER weather. The RL decision agent runs a simulated response allocation. The research agent retrieves NASA documentation. The report agent writes the final answer with a map action and charts. Named countries are filtered by real Natural Earth borders, not by a rectangle.

## Retrieval-augmented generation
The knowledge base is split along markdown headers into short chunks that keep their heading path. Retrieval fuses BM25, word TF-IDF and character TF-IDF rankings with reciprocal-rank fusion, and adds OpenAI embeddings when a key is configured. Bangla terms are expanded to English domain terms before searching. Without a language model, answers are built from the most relevant sentences of the retrieved chunks, each with a numbered citation, and the assistant says when the knowledge base does not cover a question.

## Language models and tracing
With OPENAI_API_KEY, ANTHROPIC_API_KEY or NVIDIA_API_KEY set, the supervisor routes with the model and the report agent writes the answer from the evidence. LangSmith traces every run when LANGSMITH_API_KEY is set. Without a key, every answer is assembled directly from tool outputs and retrieved text, so it never invents numbers.

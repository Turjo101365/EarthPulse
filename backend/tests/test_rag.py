from backend.app.rag.hybrid import HybridRetriever, chunk_markdown, expand_query, hybrid_retriever
from backend.app.rag.evaluation import evaluate


def test_header_aware_chunking_keeps_section_path():
    md = "# Doc\n\n## Alpha\n" + "word " * 30 + "\n\n## Beta\n### Gamma\n" + "other " * 400
    chunks = chunk_markdown(md, "Doc", "src", None, None)
    sections = {c["section"] for c in chunks}
    assert "Alpha" in sections and "Beta › Gamma" in sections
    assert sum(c["section"] == "Beta › Gamma" for c in chunks) >= 2      # long section is windowed


def test_bangla_query_expansion():
    assert "fire" in expand_query("আগুনের ঝুঁকি কেমন?") and "risk" in expand_query("আগুনের ঝুঁকি কেমন?")
    assert "fire" in expand_query("agun keno hoy")


def test_definitions_come_from_glossary():
    res = hybrid_retriever.answer("What is FRP?")
    assert res["answer"].startswith("Fire Radiative Power (FRP) is")
    assert res["citations"][0]["section"] == "FRP"


def test_out_of_scope_is_refused():
    assert hybrid_retriever.answer("Who won the football world cup?")["answer"] is None
    assert hybrid_retriever.answer("Give me a pasta recipe")["answer"] is None


def test_retrieval_quality_thresholds():
    r = evaluate()
    assert r["hit@3"] >= 0.9 and r["mrr"] >= 0.8
    assert r["answer_rate"] >= 0.9 and r["out_of_scope_refusal_rate"] == 1.0

"""
Hybrid RAG retriever and extractive answerer (works fully offline).

Index
  knowledge/**/*.md is split along markdown headers into sections, and long
  sections into ~170-word windows with 40-word overlap. Every chunk keeps its
  document title and heading path ("FIRMS > Fire Radiative Power").

Retrieval
  1. BM25 over word tokens (Okapi, k1 = 1.5, b = 0.75)
  2. TF-IDF cosine over word 1-2 grams
  3. TF-IDF cosine over character 3-5 grams (robust to spelling / product IDs)
  4. Dense cosine with OpenAI embeddings, only when OPENAI_API_KEY is set
  Rankings are merged with reciprocal-rank fusion (k = 60). Bangla / Banglish
  queries are expanded to English domain terms first.

Answering (no LLM needed)
  Sentences from the top chunks are scored against the query (TF-IDF cosine +
  term overlap), the best 3-4 are kept in document order and each carries a
  [n] citation to its chunk. Low evidence returns an explicit "not in the
  knowledge base" answer instead of guessing.
"""

from __future__ import annotations

import math
import os
import re
import threading
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

KNOWLEDGE_DIR = Path(__file__).resolve().parents[3] / "knowledge"
CHUNK_WORDS, OVERLAP_WORDS = 170, 40
RRF_K = 60
STOP = set("""a an the of to in on for and or is are was were be been by with as at from that this these those it its
into than then there their which what when where who why how do does did can could should would will may might not no
we you our your they them he she i me my about over under between also more most such each per via using use used""".split())

# Bangla / Banglish -> English domain terms (documents are in English)
GLOSSARY = {
    "আগুন": "fire", "দাবানল": "wildfire fire", "অগ্নি": "fire", "ঝুঁকি": "risk", "পূর্বাভাস": "forecast prediction",
    "স্যাটেলাইট": "satellite", "উপগ্রহ": "satellite", "সেন্সর": "sensor", "পার্থক্য": "difference compare",
    "রেজোলিউশন": "resolution", "পিক্সেল": "pixel", "তাপমাত্রা": "temperature brightness", "উজ্জ্বলতা": "brightness",
    "পোড়া": "burned area", "এলাকা": "area", "সমন্বয়": "harmonization", "মিল": "match matching", "সময়": "time",
    "দিন": "day", "রাত": "night", "বাংলাদেশ": "bangladesh", "সুন্দরবন": "sundarbans", "চট্টগ্রাম": "chittagong",
    "জুম": "jhum shifting cultivation", "নাড়া": "crop residue burning", "ধোঁয়া": "smoke", "কার্বন": "carbon emissions",
    "নির্ভুলতা": "accuracy precision", "মডেল": "model", "শ্রেণি": "class classification", "কেন": "why", "কী": "what",
    "কি": "what", "কিভাবে": "how", "কীভাবে": "how", "মানে": "meaning definition", "ব্যাখ্যা": "explain",
    "হটস্পট": "hotspot", "এফআরপি": "frp", "মোডিস": "modis", "ভিআইআরএস": "viirs", "ফার্মস": "firms",
    "হারমোনাইজেশন": "harmonization", "রিইনফোর্সমেন্ট": "reinforcement learning", "অ্যানোমালি": "anomaly isolation forest",
    "পোড়া এলাকা": "burned area",
    "agun": "fire", "jhuki": "risk", "parthokko": "difference", "ki": "what", "keno": "why", "kivabe": "how",
    "mane": "meaning", "valo": "better", "kharap": "worse", "pora": "burned", "rat": "night", "din": "day",
}

# Banglish function words that carry no topic
BANGLISH_STOP = {"e", "er", "hoy", "hoye", "ache", "ase", "chilo", "koro", "kore", "theke", "ar", "aro", "kono",
                 "kemon", "koto", "koyta", "jodi", "tahole", "na", "ki", "keno", "kivabe", "mane", "bolo", "amake"}

_SENT_SPLIT = re.compile(r"(?<=[.!?।])\s+(?=[A-Z0-9(\"'`*ঀ-৿-])")


def tokenize(text: str) -> List[str]:
    return [t for t in re.findall(r"[a-z0-9][a-z0-9_\-\.]*[a-z0-9]|[a-z0-9]", text.lower()) if t not in STOP]


def expand_query(q: str) -> str:
    extra = []
    low = q.lower()
    for k, v in GLOSSARY.items():
        if re.search(r"[ঀ-৿]", k):
            if k in q:
                extra.append(v)
        elif re.search(rf"\b{re.escape(k)}\b", low):
            extra.append(v)
    return q + (" " + " ".join(extra) if extra else "")


def _strip_md(text: str) -> str:
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*\|.*\|\s*$", lambda m: m.group(0).replace("|", " ; "), text, flags=re.M)
    text = re.sub(r"[*`>#]+", "", text)
    text = re.sub(r"(?<![A-Za-z0-9])_+|_+(?![A-Za-z0-9])", "", text)  # _emphasis_ but not FRP_MODIS
    return re.sub(r"[ \t]+", " ", text).strip()


def chunk_markdown(text: str, doc_title: str, source: str, dataset: Optional[str], category: Optional[str]) -> List[Dict[str, Any]]:
    """Header-aware chunking that keeps the heading path with each chunk."""
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)  # frontmatter
    sections: List[Tuple[List[str], List[str]]] = []
    path: List[str] = []
    body: List[str] = []
    for line in text.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)$", line)
        if m:
            if body:
                sections.append((list(path), body))
                body = []
            level = len(m.group(1))
            path = path[: level - 1] + [m.group(2).strip()]
        else:
            body.append(line)
    if body:
        sections.append((list(path), body))

    chunks = []
    for hpath, lines in sections:
        content = _strip_md("\n".join(lines))
        words = content.split()
        if len(words) < 8:
            continue
        heading = " › ".join(h for h in hpath[1:] if h) or (hpath[0] if hpath else doc_title)
        start = 0
        while start < len(words):
            window = words[start:start + CHUNK_WORDS]
            chunks.append({
                "title": doc_title, "section": heading, "content": " ".join(window),
                "source": source, "dataset": dataset, "category": category,
            })
            if start + CHUNK_WORDS >= len(words):
                break
            start += CHUNK_WORDS - OVERLAP_WORDS
    return chunks


class HybridRetriever:
    def __init__(self, knowledge_dir: Path = KNOWLEDGE_DIR):
        self.knowledge_dir = knowledge_dir
        self.chunks: List[Dict[str, Any]] = []
        self._lock = threading.Lock()
        self._built = False

    # ------------------------------------------------------------------ #
    def build(self, force: bool = False) -> Dict[str, Any]:
        with self._lock:
            if self._built and not force:
                return self.stats()
            chunks: List[Dict[str, Any]] = []
            for path in sorted(self.knowledge_dir.rglob("*.md")):
                raw = path.read_text(encoding="utf-8", errors="ignore")
                fm = dict(re.findall(r"^(\w+):\s*(.+)$", raw.split("\n---", 1)[0], flags=re.M)) if raw.startswith("---") else {}
                h1 = re.search(r"^#\s+(.+)$", raw, flags=re.M)
                title = (fm.get("title") or (h1.group(1) if h1 else path.stem.replace("_", " ").title())).strip().strip('"')
                rel = path.relative_to(self.knowledge_dir)
                chunks.extend(chunk_markdown(raw, title, fm.get("source", "EarthPulse knowledge base").strip('"'),
                                             fm.get("dataset"), rel.parts[0] if len(rel.parts) > 1 else None))
            for i, c in enumerate(chunks):
                c["id"] = f"kb-{i:04d}"
            self.chunks = chunks
            self._index()
            self._built = True
            return self.stats()

    def _index(self):
        from sklearn.feature_extraction.text import TfidfVectorizer

        texts = [f"{c['title']} {c['section']} {c['content']}" for c in self.chunks]
        self.tok = [tokenize(t) for t in texts]
        self.df = Counter(t for toks in self.tok for t in set(toks))
        self.avgdl = float(np.mean([len(t) for t in self.tok])) if self.tok else 1.0
        self.N = len(self.tok)
        self.word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words=list(STOP), min_df=1)
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)
        self.Xw = self.word_vec.fit_transform(texts)
        self.Xc = self.char_vec.fit_transform(texts)
        self.dense = None
        try:
            from .embedding_service import embedding_service
            if getattr(embedding_service, "client", None) is not None:
                self.dense = np.array([embedding_service.generate_embedding(t) for t in texts], dtype=np.float32)
                self.dense /= np.linalg.norm(self.dense, axis=1, keepdims=True) + 1e-9
        except Exception:
            self.dense = None

    def stats(self) -> Dict[str, Any]:
        return {"documents": len({c["title"] for c in self.chunks}), "chunks": len(self.chunks),
                "retrievers": ["bm25", "tfidf_word", "tfidf_char"] + (["dense_openai"] if self.dense is not None else []),
                "fusion": f"reciprocal rank fusion (k={RRF_K})"}

    # ------------------------------------------------------------------ #
    def _bm25(self, q_tokens: List[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
        scores = np.zeros(self.N)
        for t in set(q_tokens):
            n = self.df.get(t, 0)
            if not n:
                continue
            idf = math.log(1 + (self.N - n + 0.5) / (n + 0.5))
            for i, toks in enumerate(self.tok):
                f = toks.count(t)
                if f:
                    scores[i] += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * len(toks) / self.avgdl))
        return scores

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        self.build()
        if not self.chunks or not query.strip():
            return []
        q = expand_query(query)
        rankings = []
        bm = self._bm25(tokenize(q))
        rankings.append(bm)
        rankings.append((self.Xw @ self.word_vec.transform([q]).T).toarray().ravel())
        rankings.append((self.Xc @ self.char_vec.transform([q]).T).toarray().ravel())
        # Field boost: query terms in the document title or section heading
        q_terms = set(tokenize(q))
        field = np.array([len(q_terms & set(tokenize(c["title"]))) * 2.0 + len(q_terms & set(tokenize(c["section"])))
                          for c in self.chunks], dtype=float)
        if field.any():
            rankings.append(field + 1e-3 * bm)  # bm25 breaks ties between equally titled chunks
        if self.dense is not None:
            try:
                from .embedding_service import embedding_service
                v = np.array(embedding_service.generate_embedding(q), dtype=np.float32)
                rankings.append(self.dense @ (v / (np.linalg.norm(v) + 1e-9)))
            except Exception:
                pass
        fused = np.zeros(self.N)
        for r in rankings:
            order = np.argsort(-r)
            for rank, idx in enumerate(order[:50]):
                if r[idx] > 0:
                    fused[idx] += 1.0 / (RRF_K + rank + 1)
        word_sim = rankings[1]
        order = [i for i in np.argsort(-fused) if fused[i] > 0][:top_k]
        out = []
        for i in order:
            c = dict(self.chunks[i])
            c["score"] = round(float(fused[i]), 5)
            c["relevance"] = round(float(min(1.0, word_sim[i] * 2.2)), 3)
            c["bm25"] = round(float(bm[i]), 3)
            out.append(c)
        return out

    def glossary_entry(self, q_terms: set) -> Optional[Dict[str, Any]]:
        """Glossary section whose heading names one of the query terms (shortest heading wins)."""
        best = None
        for c in self.chunks:
            if c.get("category") != "glossary":
                continue
            heading = set(tokenize(c["section"]))
            if heading and heading & q_terms:
                key = (len(heading & q_terms), -len(heading))
                if best is None or key > best[0]:
                    best = (key, c)
        if best is None:
            return None
        entry = dict(best[1])
        entry.update({"score": 1.0, "relevance": 1.0, "bm25": 99.0})
        return entry

    # ------------------------------------------------------------------ #
    def answer(self, question: str, top_k: int = 4, max_sentences: int = 4) -> Dict[str, Any]:
        hits = self.search(question, top_k=top_k)
        if not hits or hits[0]["bm25"] < 1.0:
            return {"answer": None, "citations": [], "hits": hits, "confidence": 0.0}
        from sklearn.feature_extraction.text import TfidfVectorizer
        q = expand_query(question)
        # Untranslated Banglish words ("e", "hoy") should not dilute term overlap
        q_terms = {t for t in tokenize(q) if t not in GLOSSARY and t not in BANGLISH_STOP and len(t) > 2} \
            or set(tokenize(q))
        definitional = bool(re.search(r"\b(what\s+is|what\s+are|what's|define|meaning|ki|mane)\b|কী|কি\s|মানে", question, re.I))
        # Scope guard: most of the question's content terms must appear in the evidence
        evidence_terms = set(tokenize(" ".join(f"{h['title']} {h['section']} {h['content']}" for h in hits[:3])))
        coverage = len(q_terms & evidence_terms) / len(q_terms) if q_terms else 0.0
        if coverage < 0.5:
            return {"answer": None, "citations": [], "hits": hits, "confidence": 0.0, "coverage": round(coverage, 2)}
        top_score = hits[0]["score"]
        hits = [h for h in hits if h["score"] >= 0.55 * top_score]
        if definitional and q_terms:
            # "What is X?" -> the glossary entry for X when one exists
            entry = self.glossary_entry(q_terms)
            if entry is not None:
                sents = [x.strip() for x in _SENT_SPLIT.split(entry["content"]) if len(x.split()) >= 5][:3]
                return {
                    "answer": " ".join(f"{x} [1]" for x in sents),
                    "citations": [{"n": 1, "title": entry["title"], "section": entry["section"],
                                   "source": entry["source"], "relevance": 1.0}],
                    "hits": [entry], "confidence": 1.0,
                }
        cands = []
        for ci, h in enumerate(hits):
            for si, s in enumerate(_SENT_SPLIT.split(h["content"])):
                s = s.strip(" ;")
                if len(s.split()) > 45 and ":" in s:
                    # long sentence running into a formula or list: keep the defining clause
                    head = s.split(":")[0].rstrip(" ,")
                    if len(head.split()) >= 6:
                        s = head + "."
                if 6 <= len(s.split()) <= 70:
                    cands.append((ci, si, s))
        if not cands:
            return {"answer": None, "citations": [], "hits": hits, "confidence": 0.0}
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words=list(STOP)).fit([c[2] for c in cands] + [q])
        S = vec.transform([c[2] for c in cands])
        sim = (S @ vec.transform([q]).T).toarray().ravel()
        overlap = np.array([len(q_terms & set(tokenize(c[2]))) / (len(q_terms) or 1) for c in cands])
        rank_bonus = np.array([0.08 * (len(hits) - c[0]) / len(hits) for c in cands])
        score = 0.6 * sim + 0.4 * overlap + rank_bonus
        if definitional:
            # Prefer defining sentences from the best-matching document
            defn = re.compile(r"\b(is|are|refers to|measures|quantifies|means|defined as|represents)\b", re.I)
            score += np.array([(0.25 if c[0] == 0 else 0.0) + (0.15 if defn.search(c[2]) else 0.0) for c in cands])
        best = sorted(np.argsort(-score)[:max_sentences * 2], key=lambda i: -score[i])
        chosen, seen = [], set()
        for i in best:
            key = re.sub(r"\W+", "", cands[i][2].lower())[:80]
            if key in seen or score[i] < 0.15 or overlap[i] < 0.2:
                continue
            seen.add(key)
            chosen.append(i)
            if len(chosen) >= max_sentences:
                break
        if not chosen:
            return {"answer": None, "citations": [], "hits": hits, "confidence": 0.0}
        chosen.sort(key=lambda i: (cands[i][0], cands[i][1]))
        used = sorted({cands[i][0] for i in chosen})
        num = {ci: n + 1 for n, ci in enumerate(used)}
        lines = [f"{cands[i][2]} [{num[cands[i][0]]}]" for i in chosen]
        citations = [{"n": num[ci], "title": hits[ci]["title"], "section": hits[ci]["section"],
                      "source": hits[ci]["source"], "relevance": hits[ci]["relevance"]} for ci in used]
        return {"answer": " ".join(lines), "citations": citations, "hits": hits,
                "confidence": round(float(np.mean([score[i] for i in chosen])), 3)}


hybrid_retriever = HybridRetriever()

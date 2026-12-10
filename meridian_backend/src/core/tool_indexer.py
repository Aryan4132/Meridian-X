"""
tool_indexer.py — Semantic & Inverted Index Tool Retrieval Engine
Extracts tokenized capabilities from all tools in TOOL_REGISTRY and
dynamically scores and retrieves the most relevant tools for a given user prompt.
"""

import math
import re
from typing import Any

STOPWORDS = {
    "a", "about", "above", "after", "again", "all", "am", "an", "and", "any", "are",
    "as", "at", "be", "because", "been", "before", "being", "below", "between", "both",
    "but", "by", "can", "did", "do", "does", "doing", "don", "down", "during", "each",
    "few", "for", "from", "further", "had", "has", "have", "having", "he", "her", "here",
    "hers", "herself", "him", "himself", "his", "how", "i", "if", "in", "into", "is",
    "it", "its", "itself", "just", "me", "more", "most", "my", "myself", "no", "nor",
    "not", "now", "of", "off", "on", "once", "only", "or", "other", "our", "ours",
    "ourselves", "out", "over", "own", "same", "she", "should", "so", "some", "such",
    "than", "that", "the", "their", "theirs", "them", "themselves", "then", "there",
    "these", "they", "this", "those", "through", "to", "too", "under", "until", "up",
    "very", "was", "we", "were", "what", "when", "where", "which", "while", "who",
    "whom", "why", "will", "with", "you", "your", "yours", "yourself", "yourselves"
}

_TOOL_INDEX_CACHE: dict[str, dict[str, Any]] | None = None
_TOKEN_IDF: dict[str, float] = {}
_CACHE_REGISTRY_SIZE: int = 0
_TOOL_FEEDBACK_SCORES: dict[str, float] = {}


def record_tool_outcome(tool_name: str, success: bool) -> None:
    """Update bounded execution feedback score for retrieval ranking."""
    if not tool_name:
        return
    delta = 0.25 if success else -0.5
    prev = _TOOL_FEEDBACK_SCORES.get(tool_name, 0.0)
    _TOOL_FEEDBACK_SCORES[tool_name] = max(-1.5, min(1.5, prev + delta))


def tokenize(text: str) -> list[str]:
    """Tokenize camelCase, snake_case, and prose into clean alphanumeric stems."""
    if not text:
        return []

    # Split camelCase / PascalCase
    s1 = re.sub(r'([a-z0-9])([A-Z])', r'\1 \2', text)
    # Split snake_case and non-alphanumeric
    words = re.findall(r'[a-zA-Z0-9]+', s1.lower())

    tokens = []
    for w in words:
        if len(w) <= 1 or w in STOPWORDS:
            continue
        # Basic suffix normalization
        if w.endswith("ies") and len(w) > 4:
            w = w[:-3] + "y"
        elif w.endswith("es") and len(w) > 4:
            w = w[:-2]
        elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
            w = w[:-1]
        elif w.endswith("ing") and len(w) > 5:
            w = w[:-3]
        tokens.append(w)
    return tokens


def build_tool_index(force_refresh: bool = False) -> dict[str, dict[str, Any]]:
    """Builds token inverted index with IDF weights across TOOL_REGISTRY."""
    global _TOOL_INDEX_CACHE, _TOKEN_IDF, _CACHE_REGISTRY_SIZE
    from src.tools.registry import TOOL_REGISTRY

    current_size = len(TOOL_REGISTRY)
    if not force_refresh and _TOOL_INDEX_CACHE is not None and current_size == _CACHE_REGISTRY_SIZE:
        return _TOOL_INDEX_CACHE

    index: dict[str, dict[str, Any]] = {}
    doc_freq: dict[str, int] = {}
    for name, meta in TOOL_REGISTRY.items():
        name_tokens = set(tokenize(name))
        desc = meta.get("description", "")
        desc_tokens = set(tokenize(desc))

        func = meta.get("func")
        doc = getattr(func, "__doc__", "") or ""
        doc_tokens = set(tokenize(doc))
        all_tokens = name_tokens | desc_tokens | doc_tokens

        for tok in all_tokens:
            doc_freq[tok] = doc_freq.get(tok, 0) + 1

        index[name] = {
            "tier": meta.get("tier", 1),
            "name_tokens": name_tokens,
            "desc_tokens": desc_tokens,
            "doc_tokens": doc_tokens,
            "all_tokens": all_tokens,
        }

    total_docs = max(1, len(index))
    idf_map = {
        tok: math.log((total_docs + 1.0) / (df + 1.0)) + 1.0
        for tok, df in doc_freq.items()
    }
    for entry in index.values():
        entry["idf"] = {tok: idf_map.get(tok, 1.0) for tok in entry["all_tokens"]}

    _TOKEN_IDF = idf_map
    _TOOL_INDEX_CACHE = index
    _CACHE_REGISTRY_SIZE = current_size
    return index


def find_relevant_tools(prompt: str, top_k: int = 6, min_score: float = 1.5) -> list[str]:
    """
    Ranks and retrieves the top-k most relevant tools for a prompt using
    IDF-weighted token similarity + bounded execution feedback.
    """
    if not prompt or not prompt.strip():
        return []

    index = build_tool_index()
    prompt_tokens = tokenize(prompt)
    if not prompt_tokens:
        return []

    scores: dict[str, float] = {}

    for name, data in index.items():
        score = 0.0
        if name in prompt:
            score += 10.0

        for pt in prompt_tokens:
            idf_w = _TOKEN_IDF.get(pt, 1.0)
            if pt in data["name_tokens"]:
                score += 3.5 * idf_w
            if pt in data["desc_tokens"]:
                score += 2.0 * idf_w
            elif pt in data["doc_tokens"]:
                score += 1.0 * idf_w

        if score > 0:
            score += _TOOL_FEEDBACK_SCORES.get(name, 0.0)

        if score >= min_score:
            scores[name] = score

    sorted_tools = sorted(scores.keys(), key=lambda t: scores[t], reverse=True)
    return sorted_tools[:top_k]


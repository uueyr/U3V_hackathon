"""Ask about this branch: the user's question → answer from the guides (RAG). Not a main.py step.

Called by the web app:   answer = ask.ask(question, decision, explanation, season)

    1. retrieve   the guide passages closest in meaning to the question (embeddings, EMBED_MODEL),
                  added to the passages already chosen for this branch's rule
    2. answer     a local language model (LLM_MODEL) writes from those passages and the branch's
                  fixed texts only
    3. frame      CODE adds the rule, the decision, the passages and the warning label
Questions about WHEN to cut skip the model: code answers from the pruning calendar (it got them wrong).

The model never decides or changes anything: the colour comes from rules.py. It can still be wrong,
which is why every answer carries texts.ASK_LABEL and shows its passages.
Needs Ollama; without it the passages are shown with texts.ASK_OFFLINE.
"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from functools import lru_cache

import numpy as np

from . import explain, texts
from . import parameters as P
from .models import Answer, BranchDecision, Explanation, SeasonResult, Source

FORBIDDEN = ("expert", "professional", "arborist")     # we never send the user to someone else


def ask(question: str, decision: BranchDecision, explanation: Explanation | None = None,
        season: SeasonResult | None = None) -> Answer:
    """One question about one branch. explanation is None for a kept branch; season adds this tree's months."""
    own = [s.passage_id for s in explanation.sources] if explanation else []
    result = Answer(rule=texts.RULE_NAMES[decision.rule_id], decision=texts.COLOUR_LABEL[decision.colour],
                    text=texts.ASK_OFFLINE, ai_written=False, label=texts.ASK_LABEL)
    if re.search(texts.ASK_WHEN_WORDS, question.lower()):
        result.text, result.label = _when(decision, season), texts.ASK_WHEN_LABEL
        result.passages = [_passage(texts.ASK_WHEN_SOURCE)]
        return result
    try:
        found = [source.passage_id for source, _ in retrieve(question)]
        ids = list(dict.fromkeys(own + found))
    except (urllib.error.URLError, TimeoutError, KeyError):
        result.passages = [_passage(i) for i in own]
        return result
    result.passages = [_passage(i) for i in ids]
    try:
        text = _generate(_prompt(question, decision, explanation, result.passages, season)).strip()
    except (urllib.error.URLError, TimeoutError, KeyError):
        return result
    if not text or "don't cover this" in text.lower() or any(word in text.lower() for word in FORBIDDEN):
        text = texts.ASK_NOT_COVERED
    result.text, result.ai_written = text, text != texts.ASK_NOT_COVERED
    return result


def _when(decision: BranchDecision, season: SeasonResult | None) -> str:
    """The fixed answer to "when can I cut this?", from the decision and the pruning calendar."""
    if decision.colour == "green":
        return texts.ASK_WHEN_KEEP
    if (decision.check_key or decision.rule_id) in ("R1_water_sprout", "group_up"):
        text = texts.ASK_WHEN_ANY_TIME
    elif season is None:
        text = texts.ASK_WHEN_UNKNOWN
    elif not season.windows:
        text = texts.ASK_WHEN_NO_TREE
    else:
        months = " or ".join(w.months for w in season.windows)
        today = texts.ASK_WHEN_GOOD if season.right_season else texts.ASK_WHEN_BAD
        text = texts.ASK_WHEN_MONTHS.format(tree=season.tree_type, months=months, today=today)
    return f"{texts.ASK_WHEN_CHECK_FIRST} {text}" if decision.colour == "yellow" else text


def retrieve(question: str, k: int = P.ASK_PASSAGES) -> list[tuple[Source, str]]:
    """The k guide passages closest in meaning to the question."""
    ids, vectors = _index()
    query = _embed(["search_query: " + question])[0]
    best = np.argsort(-(vectors @ query))[:k]
    return [_passage(ids[i]) for i in best]


@lru_cache(maxsize=1)
def _index() -> tuple[list[str], np.ndarray]:
    """Vectors of all passages, made once per run of the program (81 passages: a few seconds)."""
    rows = explain._knowledge()
    return list(rows), _embed([f"search_document: {r['topic'].replace('_', ' ')}. {r['text']}" for r in rows.values()])


def _passage(passage_id: str) -> tuple[Source, str]:
    row = explain._knowledge()[passage_id]
    return explain._source(row), row["text"]


def _prompt(question: str, decision: BranchDecision, e: Explanation | None, passages: list,
            season: SeasonResult | None = None) -> str:
    facts = [f"Decision for this branch: {texts.COLOUR_LABEL[decision.colour].upper()}",
             f"Rule: {texts.RULE_NAMES[decision.rule_id]}"]
    if e is None:
        facts.append("Why: no pruning rule applies to this branch, so it stays.")
    else:
        facts.append(f"Why: {e.why}")
        if e.check:
            facts.append(f"Check at the tree: {e.check} If yes: {e.if_yes} If no: {e.if_no}")
        if decision.colour == "red" and e.how:
            facts.append(f"How to cut: {e.how}")
    facts += texts.ASK_FACTS
    if season is not None and season.windows:
        months = " or ".join(w.months for w in season.windows)
        facts.append(f"Best months to prune {season.tree_type}: {months}.")
    guide = "\n".join(f"- {text}" for _, text in passages)
    return "\n".join(facts) + f"\n\nGuide passages:\n{guide}\n\nQuestion: {question}\nAnswer:"


def _call(path: str, body: dict) -> dict:
    request = urllib.request.Request(P.OLLAMA_URL + path, json.dumps(body).encode(),
                                     {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=P.LLM_TIMEOUT_S) as response:
        return json.load(response)


def _embed(inputs: list[str]) -> np.ndarray:
    vectors = np.array(_call("/api/embed", {"model": P.EMBED_MODEL, "input": inputs})["embeddings"], np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def _generate(prompt: str) -> str:
    return _call("/api/generate", {"model": P.LLM_MODEL, "system": texts.ASK_SYSTEM, "prompt": prompt,
                                   "stream": False, "options": {"temperature": 0}})["response"]

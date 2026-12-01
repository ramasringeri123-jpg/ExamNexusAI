"""Stage 7: Topic detection & classification.

* If the student pasted a syllabus, it is parsed into units → subtopics and every
  question is mapped to the closest subtopic by embedding similarity.
* Otherwise topics are discovered automatically with K-Means over question
  embeddings and labelled with their top TF-IDF keywords.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np

from .embeddings import embed


@dataclass
class TopicDef:
    name: str
    unit: str = ""
    keywords: list[str] = field(default_factory=list)
    from_syllabus: bool = False


UNIT_RE = re.compile(r"^\s*(unit|module|chapter|part)\s*[-–:]?\s*([ivx]+|\d+)\s*[-–:.)]?\s*(.*)$", re.I)


def parse_syllabus(syllabus: str) -> list[TopicDef]:
    """Parse text like:
        UNIT I  AUTOMATA FUNDAMENTALS
        Introduction to formal proof – Finite Automata – DFA – NFA – ε-NFA
    into TopicDefs (one per subtopic, grouped under its unit).
    """
    topics: list[TopicDef] = []
    unit_label = ""
    unit_title = ""
    for raw in syllabus.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = UNIT_RE.match(line)
        if m:
            unit_label = f"{m.group(1).title()} {m.group(2).upper()}"
            rest = m.group(3).strip()
            # title may be followed by ':' and subtopics on the same line
            if ":" in rest:
                unit_title, rest = [p.strip() for p in rest.split(":", 1)]
            elif re.search(r"\s[–—;,•-]\s|,", rest):
                # "UNIT II Regular expressions – Pumping lemma": first item doubles as the unit title
                unit_title = re.split(r"\s*[–—;,•]\s*|\s+-\s+", rest)[0].strip()
            else:
                unit_title, rest = rest, ""
            unit_title = re.sub(r"\s*\d+\s*(hrs?|hours?|periods?)?\s*$", "", unit_title, flags=re.I)
            if not rest:
                continue
            line = rest
        parts = re.split(r"\s*[–—;,•]\s*|\s+-\s+|\.\s+", line)
        unit_name = f"{unit_label}: {unit_title}".strip(": ") if unit_label else unit_title
        for p in parts:
            p = re.sub(r"\s*\d+\s*(hrs?|hours?|periods?)\s*$", "", p, flags=re.I).strip(" .:-")
            if 3 <= len(p) <= 120 and sum(c.isalpha() for c in p) >= 3:
                topics.append(TopicDef(name=p[:1].upper() + p[1:], unit=unit_name, from_syllabus=True))
    # de-duplicate
    seen, out = set(), []
    for t in topics:
        key = t.name.lower()
        if key not in seen:
            seen.add(key)
            out.append(t)
    return out


def classify_to_syllabus(question_texts: list[str], topics: list[TopicDef]) -> tuple[list[int], list[float]]:
    """Return (topic index, similarity) for each question."""
    topic_texts = [f"{t.name}. {t.unit}" for t in topics]
    vecs = embed(topic_texts + question_texts)
    T, Q = vecs[: len(topics)], vecs[len(topics):]
    sims = Q @ T.T
    idx = sims.argmax(axis=1)
    return idx.tolist(), sims.max(axis=1).tolist()


def discover_topics(question_texts: list[str], q_embeddings: np.ndarray) -> tuple[list[TopicDef], list[int]]:
    n = len(question_texts)
    if n == 0:
        return [], []
    k = max(1, min(12, round(math.sqrt(n / 2))))
    if n < 4:
        k = 1
    from sklearn.cluster import KMeans
    from sklearn.feature_extraction.text import TfidfVectorizer

    labels = KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(q_embeddings) if k > 1 else np.zeros(n, int)
    tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), max_features=4000, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z\-]{2,}\b")
    try:
        M = tfidf.fit_transform(question_texts)
        vocab = np.array(tfidf.get_feature_names_out())
    except ValueError:
        M, vocab = None, np.array([])
    generic = {"explain", "define", "write", "short", "note", "notes", "discuss", "describe", "give", "example",
               "state", "prove", "construct", "draw", "list", "briefly", "detail", "suitable", "neat", "diagram",
               "differentiate", "compare", "marks", "following", "obtain", "show", "find", "consider", "design"}
    topics: list[TopicDef] = []
    for c in range(k):
        rows = np.where(labels == c)[0]
        kws: list[str] = []
        if M is not None and len(rows):
            scores = np.asarray(M[rows].mean(axis=0)).ravel()
            for i in scores.argsort()[::-1]:
                w = vocab[i]
                if any(g in w.split() for g in generic):
                    continue
                if any(w in x or x in w for x in kws):
                    continue
                kws.append(w)
                if len(kws) >= 4:
                    break
        name = " / ".join(k_.title() for k_ in kws[:2]) or f"Topic {c + 1}"
        topics.append(TopicDef(name=name, keywords=kws))
    return topics, labels.tolist()

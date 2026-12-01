"""Stage 5–6: Exact-repeat detection, semantic similarity and question clustering."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

import numpy as np

from ..config import settings


@dataclass
class ClusterResult:
    member_indices: list[int]
    representative_index: int
    has_exact_repeat: bool


def cluster_questions(normalized: list[str], embeddings: np.ndarray, threshold: float | None = None) -> list[ClusterResult]:
    """Group questions whose cosine similarity >= threshold.

    1. Exact repeats (identical normalised text) are merged first.
    2. Agglomerative clustering (average linkage, cosine distance) on the unique texts.
    """
    threshold = threshold or settings.SIMILARITY_THRESHOLD
    n = len(normalized)
    if n == 0:
        return []

    # --- exact repeats
    groups: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(normalized):
        groups[t].append(i)
    keys = list(groups.keys())
    rep_idx = [groups[k][0] for k in keys]

    if len(keys) == 1:
        labels = np.array([0])
    else:
        from sklearn.cluster import AgglomerativeClustering

        X = embeddings[rep_idx]
        model = AgglomerativeClustering(
            n_clusters=None, metric="cosine", linkage="average", distance_threshold=1 - threshold
        )
        labels = model.fit_predict(X)

    by_label: dict[int, list[int]] = defaultdict(list)
    exact_flag: dict[int, bool] = defaultdict(bool)
    for k, lab in zip(keys, labels):
        by_label[int(lab)].extend(groups[k])
        if len(groups[k]) > 1:
            exact_flag[int(lab)] = True

    results: list[ClusterResult] = []
    for lab, members in by_label.items():
        members = sorted(members)
        if len(members) == 1:
            rep = members[0]
        else:
            sub = embeddings[members]
            centroid = sub.mean(axis=0)
            rep = members[int(np.argmax(sub @ centroid))]
        results.append(ClusterResult(members, rep, exact_flag[lab]))
    results.sort(key=lambda c: -len(c.member_indices))
    return results


def most_common(values):
    vals = [v for v in values if v is not None]
    if not vals:
        return None
    return Counter(vals).most_common(1)[0][0]

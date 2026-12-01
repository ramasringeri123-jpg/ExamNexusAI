"""Stage 9–10: Historical frequency, repetition-interval and trend analysis.

IMPORTANT: every score produced here is a *historical estimate* computed only from
the papers the student uploaded. It is NOT a guarantee that a question will appear.

Cluster (question-level) score, 0..1:
    0.35 * frequency      – share of exam years in which the question appeared
    0.25 * recency        – appearances weighted towards recent years (exponential decay)
    0.15 * interval_due   – is the question "due" given its typical repetition gap?
    0.15 * topic_strength – how consistently its topic appears across years
    0.10 * marks_weight   – long-answer questions weigh slightly more
"""
from __future__ import annotations

from statistics import mean

WEIGHTS = {"frequency": 0.35, "recency": 0.25, "interval_due": 0.15, "topic_strength": 0.15, "marks_weight": 0.10}
HIGH, MEDIUM = 0.55, 0.30
DECAY = 0.75  # each older exam year counts 75% of the next one


def band(score: float) -> str:
    return "high" if score >= HIGH else "medium" if score >= MEDIUM else "low"


def year_weights(all_years: list[int]) -> dict[int, float]:
    ys = sorted(set(all_years), reverse=True)
    return {y: DECAY ** i for i, y in enumerate(ys)}


def interval_stats(years: list[int]) -> dict:
    ys = sorted(set(years))
    gaps = [b - a for a, b in zip(ys, ys[1:])]
    return {"gaps": gaps, "mean_gap": round(mean(gaps), 2) if gaps else None, "last_year": ys[-1] if ys else None}


def interval_due_score(years: list[int], target_year: int) -> float:
    st = interval_stats(years)
    if not st["last_year"]:
        return 0.0
    since = target_year - st["last_year"]
    if st["mean_gap"] is None:
        # appeared once: mildly "due" if it was a while ago, but not strongly
        return min(1.0, 0.3 + 0.15 * max(0, since - 1))
    return max(0.0, min(1.0, since / st["mean_gap"]))


def score_cluster(
    years: list[int],
    all_years: list[int],
    target_year: int,
    topic_year_share: float,
    avg_marks: float | None,
    max_marks: float,
) -> tuple[float, dict]:
    distinct_exam_years = sorted(set(all_years)) or [target_year - 1]
    yw = year_weights(distinct_exam_years)
    appeared = sorted(set(y for y in years if y))

    frequency = len(appeared) / len(distinct_exam_years) if distinct_exam_years else 0.0
    recency = sum(yw.get(y, 0) for y in appeared) / (sum(yw.values()) or 1)
    interval_due = interval_due_score(appeared, target_year) if appeared else 0.0
    marks_weight = (avg_marks or 0) / max_marks if max_marks else 0.0

    parts = {
        "frequency": round(frequency, 3),
        "recency": round(recency, 3),
        "interval_due": round(interval_due, 3),
        "topic_strength": round(topic_year_share, 3),
        "marks_weight": round(min(1.0, marks_weight), 3),
    }
    score = sum(WEIGHTS[k] * v for k, v in parts.items())
    # a question that appeared only once can never be "high"
    if len(appeared) <= 1:
        score = min(score, HIGH - 0.01)
    parts.update(interval_stats(appeared))
    parts["appearances"] = len(appeared)
    parts["exam_years_analyzed"] = len(distinct_exam_years)
    return round(score, 4), parts


def score_topic(topic_years: list[int], all_years: list[int], cluster_scores: list[float], question_count: int, total_questions: int) -> tuple[float, dict]:
    distinct = sorted(set(all_years)) or [0]
    yw = year_weights(distinct)
    appeared = sorted(set(y for y in topic_years if y))
    coverage = len(appeared) / len(distinct)
    recency = sum(yw.get(y, 0) for y in appeared) / (sum(yw.values()) or 1)
    share = question_count / total_questions if total_questions else 0
    top_cluster = max(cluster_scores) if cluster_scores else 0
    # share is normalised so a topic with 25%+ of all questions saturates
    score = 0.40 * coverage + 0.25 * recency + 0.20 * min(1.0, share * 4) + 0.15 * top_cluster
    trend = "rising" if len(distinct) >= 3 and recency > coverage + 0.1 else "falling" if recency + 0.1 < coverage else "steady"
    return round(score, 4), {
        "year_coverage": round(coverage, 3),
        "recency": round(recency, 3),
        "question_share": round(share, 3),
        "best_question_score": round(top_cluster, 3),
        "years": appeared,
        "trend": trend,
    }

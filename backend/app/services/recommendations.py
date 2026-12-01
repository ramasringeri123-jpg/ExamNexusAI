"""Stage 13: Personalised learning recommendations & study plan.

priority(topic) = historical_score × (1 − mastery) × marks_factor
Mastery comes from the student's practice ratings (exponential moving average).
"""
from __future__ import annotations

from datetime import date, timedelta


def mastery_update(old: float, rating: float, attempts: int) -> float:
    alpha = 0.5 if attempts < 3 else 0.3
    return round(old * (1 - alpha) + rating * alpha, 3)


def build_plan(topics: list[dict], exam_date: str, hours_per_day: float = 3.0) -> dict:
    """topics: [{name, unit, score, band, mastery, avg_marks, question_count}]"""
    ranked = []
    for t in topics:
        marks_factor = 1 + min(1.0, (t.get("avg_marks") or 5) / 20)
        weakness = 1 - t.get("mastery", 0)
        pr = round(t["score"] * (0.35 + weakness) * marks_factor, 4)
        ranked.append({**t, "priority": pr, "weak": t.get("mastery", 0) < 0.5})
    ranked.sort(key=lambda x: -x["priority"])

    today = date.today()
    try:
        end = date.fromisoformat(exam_date) if exam_date else today + timedelta(days=14)
    except ValueError:
        end = today + timedelta(days=14)
    days = max(1, (end - today).days)
    revision_days = 1 if days <= 4 else 2 if days <= 10 else 3
    study_days = max(1, days - revision_days)

    total_pr = sum(r["priority"] for r in ranked) or 1
    total_hours = study_days * hours_per_day
    for r in ranked:
        r["suggested_hours"] = round(max(0.5, total_hours * r["priority"] / total_pr), 1)

    schedule, day_idx, used = [], 0, 0.0
    current: list[dict] = []
    for r in ranked:
        remaining = r["suggested_hours"]
        while remaining > 0 and day_idx < study_days:
            take = min(remaining, hours_per_day - used)
            current.append({"topic": r["name"], "hours": round(take, 1)})
            used += take
            remaining -= take
            if used >= hours_per_day - 1e-6:
                schedule.append({"date": (today + timedelta(days=day_idx)).isoformat(), "items": current})
                current, used, day_idx = [], 0.0, day_idx + 1
    if current:
        schedule.append({"date": (today + timedelta(days=day_idx)).isoformat(), "items": current})
        day_idx += 1
    for i in range(revision_days):
        d = today + timedelta(days=max(day_idx, study_days) + i)
        if d <= end:
            schedule.append({"date": d.isoformat(), "items": [{"topic": "Revision: high-frequency questions + weak topics", "hours": hours_per_day}]})

    tips = []
    weak_high = [r["name"] for r in ranked if r["weak"] and r["band"] == "high"][:5]
    if weak_high:
        tips.append("Start with high-frequency topics you rated weak: " + ", ".join(weak_high) + ".")
    long_q = [r["name"] for r in ranked if (r.get("avg_marks") or 0) >= 10][:3]
    if long_q:
        tips.append("These topics are usually asked as long answers — practise full-length write-ups: " + ", ".join(long_q) + ".")
    tips.append("Scores are historical estimates from the papers you uploaded, not guarantees. Cover the whole syllabus at least once.")
    return {"days_left": days, "ranked_topics": ranked, "schedule": schedule, "tips": tips}

"""Adaptive, learner-controlled history study plans without hidden testing.

The engine organizes already-curated historical records into an engaging path.
It does not generate historical facts, infer causation, or start assessments.
"""

# ruff: noqa: I001 - keep project import grouping consistent

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from historypy.core.dataset import HistoricalDataset
from historypy.research.learning import learning_experience_data


_ALLOWED_FORMATS = {"story", "mystery", "map", "timeline", "elsewhere", "storyboard", "evidence"}
_DEFAULT_ORDER = ("story", "mystery", "map", "timeline", "elsewhere", "storyboard", "evidence")
_CARD_META = {
    "story": ("Begin with the story", "story", 4, "Understand the recorded event and its context."),
    "mystery": ("Explore the historical mystery", "mystery", 3, "Examine questions and claims that researchers can investigate."),
    "map": ("Explore the places", "map", 3, "Connect the event to its explicitly recorded places."),
    "timeline": ("See the event in time", "timeline", 3, "Place the event alongside the dataset's recorded chronology."),
    "elsewhere": ("Look beyond this place", "elsewhere", 3, "Explore other events with comparable overlapping dates."),
    "storyboard": ("See the whole sequence", "storyboard", 3, "Review the structured visual outline without inventing missing scenes."),
    "evidence": ("Follow the evidence", "evidence", 4, "Inspect claims, source records, and recorded evidence links."),
}


@dataclass(frozen=True, slots=True)
class LearningPreferences:
    """Optional presentation preferences; these are choices, not fixed learning styles."""

    preferred_formats: tuple[str, ...] = ()
    language: str | None = None
    allow_format_switching: bool = True

    def __post_init__(self) -> None:
        unknown = set(self.preferred_formats) - _ALLOWED_FORMATS
        if unknown:
            raise ValueError(f"Unsupported learning format(s): {', '.join(sorted(unknown))}")
        if len(set(self.preferred_formats)) != len(self.preferred_formats):
            raise ValueError("preferred_formats cannot contain duplicates")
        if self.language is not None and not self.language.strip():
            raise ValueError("language cannot be blank")


def create_learning_path(
    dataset: HistoricalDataset,
    event_id: str,
    *,
    preferences: LearningPreferences | None = None,
    study_minutes: int = 23,
) -> dict[str, Any]:
    """Build a learner-controlled seven-part study path from sourced dataset records.

    The schedule is a suggested pacing aid, not a test or a claim that memory is
    guaranteed. Review reminders revisit learning materials and never contain
    quiz questions, scores, grading, or pass/fail outcomes.
    """
    if not isinstance(study_minutes, int) or isinstance(study_minutes, bool):
        raise TypeError("study_minutes must be an integer")
    if study_minutes < 7 or study_minutes > 180:
        raise ValueError("study_minutes must be between 7 and 180")
    if preferences is None:
        preferences = LearningPreferences()
    if not isinstance(preferences, LearningPreferences):
        raise TypeError("preferences must be LearningPreferences or None")

    data = learning_experience_data(dataset, event_id)
    section_data = {
        "story": data["story"],
        "mystery": data["mystery"],
        "map": data["map"],
        "timeline": data["timeline"],
        "elsewhere": data["elsewhere"],
        "storyboard": data["storyboard"],
        "evidence": data["evidence"],
    }

    # Ordered preferences define the learner's route. Unspecified sections
    # remain available afterward in the standard order.
    preferred = list(preferences.preferred_formats)
    recommended_start = preferred[0] if preferred else "story"
    section_order = preferred + [key for key in _DEFAULT_ORDER if key not in preferred]
    cards = []
    base_total = sum(_CARD_META[key][2] for key in _DEFAULT_ORDER)
    for key in section_order:
        title, mode, weight, objective = _CARD_META[key]
        payload = section_data[key]
        has_content = bool(payload)
        if key == "elsewhere":
            has_content = bool(payload["events"])
        elif key == "evidence":
            has_content = bool(payload["items"] or payload["sources"])
        elif key == "map":
            has_content = bool(payload["places"])
        elif key == "mystery":
            has_content = bool(payload["claims"] or payload["prompts"])
        minutes = max(1, round(study_minutes * weight / base_total))
        cards.append({
            "id": key,
            "title": title,
            "mode": mode,
            "objective": objective,
            "recommended_minutes": minutes,
            "available": has_content,
            "content": payload,
        })

    allocated = sum(card["recommended_minutes"] for card in cards)
    # Correct rounding drift without changing the seven-section structure.
    cards[0]["recommended_minutes"] += study_minutes - allocated

    return {
        "event_id": data["event_id"],
        "title": data["title"],
        "date": data["date"],
        "learning_path": cards,
        "learner_controls": {
            "preferred_formats": list(preferences.preferred_formats),
            "recommended_start": recommended_start,
            "allow_format_switching": preferences.allow_format_switching,
            "language_preference": preferences.language,
            "note": "Preferences change presentation, not the historical evidence or its meaning.",
        },
        "study_plan": {
            "recommended_total_minutes": study_minutes,
            "pacing": "Suggested timing only; learners may pause, skip, or revisit any section.",
        },
        "memory_support": {
            "review_schedule_days": [1, 3, 7, 14, 30],
            "review_activities": [
                "Revisit the story summary and its recorded context.",
                "Look through the timeline and map again.",
                "Compare the recorded claims with their supporting or contradicting evidence.",
            ],
            "note": (
                "Optional, non-graded revisits to learning materials. No quiz, score, "
                "grading, or test is started. Review can support retention but cannot guarantee it."
            ),
        },
        "assessment": {
            "available": False,
            "locked": True,
            "unlock_phrase": "আমাকে টেস্ট কর",
            "message": "Quiz & Challenge remains unavailable until the learner explicitly asks to be tested.",
        },
        "historical_integrity": {
            "facts_generated": False,
            "causal_inference": False,
            "missing_information_invented": False,
            "source_authenticity_guaranteed": False,
            "note": (
                "This path reorganizes curated dataset content. It does not authenticate sources "
                "or independently establish historical truth."
            ),
        },
    }


_REVIEW_MATERIALS = (
    ("story",),
    ("timeline", "map"),
    ("storyboard",),
    ("mystery", "evidence"),
    ("story", "timeline", "map", "storyboard", "evidence"),
)


def build_memory_review_schedule(
    study_date: date | str,
    *,
    intervals_days: tuple[int, ...] = (1, 3, 7, 14, 30),
) -> dict[str, Any]:
    """Create optional dated revisits of study materials, never a quiz.

    The study date is the learner's local calendar date in ISO format or a
    Python date/datetime. Review dates are calendar-day offsets, not
    notifications or guarantees of retention.
    """
    if isinstance(study_date, str):
        try:
            start = date.fromisoformat(study_date)
        except ValueError as exc:
            raise ValueError("study_date must be an ISO date (YYYY-MM-DD)") from exc
    elif isinstance(study_date, datetime):
        start = study_date.date()
    elif isinstance(study_date, date):
        start = study_date
    else:
        raise TypeError("study_date must be a date, datetime, or ISO date string")

    try:
        intervals = tuple(intervals_days)
    except TypeError as exc:
        raise TypeError("intervals_days must be an iterable of positive integers") from exc
    if not intervals:
        raise ValueError("intervals_days cannot be empty")
    if any(not isinstance(day, int) or isinstance(day, bool) or day <= 0 for day in intervals):
        raise ValueError("every review interval must be a positive integer")
    if tuple(sorted(set(intervals))) != intervals:
        raise ValueError("review intervals must be strictly increasing and unique")

    reviews = []
    for index, day in enumerate(intervals):
        materials = _REVIEW_MATERIALS[min(index, len(_REVIEW_MATERIALS) - 1)]
        reviews.append({
            "day_after_study": day,
            "due_date": (start + timedelta(days=day)).isoformat(),
            "sections_to_revisit": list(materials),
            "graded": False,
            "activity": "Revisit the named learning materials; no questions or score are presented.",
        })
    return {
        "study_date": start.isoformat(),
        "reviews": reviews,
        "optional": True,
        "graded": False,
        "retention_guaranteed": False,
        "note": (
            "These are optional reminders to revisit learning materials. "
            "They do not assess the learner or guarantee memory retention."
        ),
    }

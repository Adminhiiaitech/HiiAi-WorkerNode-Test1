from copy import deepcopy
from datetime import date
from math import isfinite
from typing import Any, Dict, Optional


def _normalize_years(value: Any, field: str) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a non-negative number or None")
    try:
        years = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must be a non-negative number or None") from error
    if not isfinite(years) or years < 0:
        raise ValueError(f"{field} must be a non-negative number or None")
    return years


def resolve_ongoing_experience_dates(
    structured_resume: Dict[str, Any],
    evaluation_date: date,
) -> Dict[str, Any]:
    if not isinstance(structured_resume, dict):
        raise ValueError("Structured resume must be an object")
    resolved_resume = deepcopy(structured_resume)
    experiences = resolved_resume.get("experience", [])
    if not isinstance(experiences, list):
        raise ValueError("Resume experience must be a list")

    evaluation_month = evaluation_date.strftime("%Y-%m")
    for experience in experiences:
        if not isinstance(experience, dict):
            raise ValueError("Resume experience records must be objects")
        duration = experience.get("duration")
        if not isinstance(duration, str):
            continue
        normalized_duration = duration.rstrip(" .,)").casefold()
        is_ongoing = normalized_duration.endswith(
            ("present", "current", "now", "ongoing", "to date")
        )
        if not experience.get("end_date") and is_ongoing:
            experience["end_date"] = evaluation_month

    return resolved_resume


def calculate_relevant_experience(
    structured_resume: Dict[str, Any],
    jev_result: Dict[str, Any],
    minimum_years: Any = None,
    maximum_years: Any = None,
) -> Dict[str, Any]:
    if not isinstance(structured_resume, dict):
        raise ValueError("Structured resume must be an object")
    if not isinstance(jev_result, dict):
        raise ValueError("JEV result must be an object")

    minimum_years = _normalize_years(minimum_years, "minimum_years")
    maximum_years = _normalize_years(maximum_years, "maximum_years")
    if (
        minimum_years is not None
        and maximum_years is not None
        and minimum_years > maximum_years
    ):
        raise ValueError("minimum_years cannot exceed maximum_years")

    experiences = structured_resume.get("experience", [])
    if not isinstance(experiences, list):
        raise ValueError("Resume experience must be a list")
    answers = jev_result.get("answers")
    experience_question_map = jev_result.get("experience_question_map")
    if not isinstance(answers, dict):
        raise ValueError("JEV answers must be an object")
    if not isinstance(experience_question_map, dict):
        raise ValueError("JEV experience_question_map must be an object")

    question_indexes = list(experience_question_map.values())
    if (
        any(
            not isinstance(question_id, str)
            or not isinstance(index, int)
            or isinstance(index, bool)
            or question_id != f"experience_relevance_{index}"
            or index < 0
            for question_id, index in experience_question_map.items()
        )
        or len(set(question_indexes)) != len(question_indexes)
        or sorted(question_indexes) != list(range(len(experiences)))
    ):
        raise ValueError("JEV experience_question_map does not match resume records")

    relevant_months = set()
    relevant_roles = []
    excluded_roles = []
    unclear_roles = []

    for question_id, index in sorted(
        experience_question_map.items(),
        key=lambda item: item[1],
    ):
        experience = experiences[index]
        if not isinstance(experience, dict):
            raise ValueError("Resume experience records must be objects")

        answer = answers.get(question_id)
        if not isinstance(answer, dict):
            raise ValueError(f"Invalid experience relevance answer: {question_id}")
        choice = answer.get("choice")
        role_name = experience.get("role", "")

        if choice == "not_relevant":
            excluded_roles.append(role_name)
            continue

        if choice == "unclear":
            unclear_roles.append(role_name)
            continue

        if choice != "relevant":
            raise ValueError(
                f"Unexpected experience relevance decision: {choice}"
            )
        
        start = experience.get("start_date")
        end = experience.get("end_date")
        if not start or not end:
            unclear_roles.append(experience.get("role", ""))
            continue
        try:
            start_year, start_month = map(int, start.split("-"))
            end_year, end_month = map(int, end.split("-"))
            date(start_year, start_month, 1)
            date(end_year, end_month, 1)
            start_index = start_year * 12 + start_month
            end_index = end_year * 12 + end_month
            if end_index < start_index:
                raise ValueError("End date precedes start date")
        except (ValueError, TypeError, AttributeError):
            unclear_roles.append(experience.get("role", ""))
            continue

        relevant_months.update(range(start_index, end_index + 1))
        relevant_roles.append(
            {
                "role": experience.get("role"),
                "company": experience.get("company"),
                "duration_years": experience.get("duration_years"),
            }
        )

    review_required = bool(unclear_roles)

    relevant_years = round(len(relevant_months) / 12, 2)
    score = (
        15.0
        if minimum_years == 0
        else round(min(relevant_years / minimum_years, 1.0) * 15, 2)
        if minimum_years is not None
        else None
    )
    return {
        "relevant_years": relevant_years,
        "minimum_years": minimum_years,
        "maximum_years": maximum_years,
        "score": score,
        "max_score": 15,
        "relevant_roles": relevant_roles,
        "excluded_roles": excluded_roles,
        "unclear_roles": unclear_roles,
        "review_required": review_required,
    }

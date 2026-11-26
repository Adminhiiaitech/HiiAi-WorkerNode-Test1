from datetime import date

import pytest

from app.services.jev.experience_scoring_service import (
    calculate_relevant_experience,
    resolve_ongoing_experience_dates,
)


def test_relevant_experience_counts_overlapping_months_once() -> None:
    resume = {
        "experience": [
            {
                "role": "Engineer",
                "company": "A",
                "start_date": "2020-01",
                "end_date": "2021-12",
                "duration_years": 2,
            },
            {
                "role": "Consultant",
                "company": "B",
                "start_date": "2021-01",
                "end_date": "2022-12",
                "duration_years": 2,
            },
            {"role": "Unrelated", "start_date": None, "end_date": None},
        ],
    }
    jev_result = {
        "experience_question_map": {
            "experience_relevance_0": 0,
            "experience_relevance_1": 1,
            "experience_relevance_2": 2,
        },
        "answers": {
            "experience_relevance_0": {"choice": "relevant"},
            "experience_relevance_1": {"choice": "relevant"},
            "experience_relevance_2": {"choice": "not_relevant"},
        },
    }

    result = calculate_relevant_experience(
        resume,
        jev_result,
        minimum_years=4,
        maximum_years=6,
    )

    assert result["relevant_years"] == 3.0
    assert result["score"] == 11.25
    assert result["excluded_roles"] == ["Unrelated"]
    assert len(result["relevant_roles"]) == 2


def test_missing_dates_on_relevant_role_require_review() -> None:
    with pytest.raises(ValueError, match="cannot be calculated reliably"):
        calculate_relevant_experience(
            {"experience": [{"role": "Engineer", "start_date": None}]},
            {
                "experience_question_map": {
                    "experience_relevance_0": 0,
                },
                "answers": {
                    "experience_relevance_0": {"choice": "relevant"},
                },
            },
            minimum_years=1,
        )


def test_missing_minimum_makes_experience_score_not_applicable() -> None:
    result = calculate_relevant_experience(
        {
            "experience": [
                {
                    "role": "Engineer",
                    "start_date": "2020-01",
                    "end_date": "2020-12",
                }
            ]
        },
        {
            "experience_question_map": {
                "experience_relevance_0": 0,
            },
            "answers": {
                "experience_relevance_0": {"choice": "relevant"},
            },
        },
    )

    assert result["relevant_years"] == 1.0
    assert result["score"] is None


def test_ongoing_role_uses_fixed_evaluation_month() -> None:
    resume = {
        "experience": [
            {
                "role": "Engineer",
                "duration": "2020-01 to Present",
                "start_date": "2020-01",
                "end_date": None,
            }
        ]
    }

    resolved = resolve_ongoing_experience_dates(resume, date(2026, 11, 14))

    assert resolved["experience"][0]["end_date"] == "2026-11"
    assert resume["experience"][0]["end_date"] is None

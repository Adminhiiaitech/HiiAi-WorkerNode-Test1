
from app.services.jev.writing_analysis import (
    summarize_writing_analysis,
)


CRITERIA = [
    ("sentence_variation", 6),
    ("language_predictability", 4),
    ("writing_consistency", 5),
    ("repetition", 6),
    ("personal_writing_characteristics", 7),
]


def make_analysis():
    return {
        "status": "evaluated",
        "authorship": "undetermined",
        "criteria": [
            {
                "name": name,
                "score": score,
                "observation": "Example observation",
                "evidence": [],
            }
            for name, score in CRITERIA
        ],
    }


def test_weighted_score():
    result = summarize_writing_analysis(
        make_analysis(),
        "A sample resume with multiple sentences.",
    )

    assert result["score"] == 56.0
    assert result["status"] == "evaluated"


def test_insufficient_text():
    analysis = make_analysis()
    analysis["status"] = "insufficient_text"

    result = summarize_writing_analysis(
        analysis,
        "Python FastAPI SQL",
    )

    assert result["score"] is None


def test_invalid_evidence():
    analysis = make_analysis()

    analysis["criteria"][0]["evidence"] = [
        "This sentence does not exist"
    ]

    result = summarize_writing_analysis(
        analysis,
        "Actual resume content",
    )

    assert result["score"] is None
    assert result["status"] == "invalid_evidence"


def test_evidence_matching_ignores_formatting_differences():
    analysis = make_analysis()
    analysis["criteria"][0]["evidence"] = [
        "BUILT APIs improved reliability"
    ]

    result = summarize_writing_analysis(
        analysis,
        "Built APIs, improved reliability.",
    )

    assert result["score"] == 56.0
    assert result["status"] == "evaluated"


def test_empty_or_paraphrased_evidence_is_invalid():
    for quote in ("", "Created services that made systems more reliable"):
        analysis = make_analysis()
        analysis["criteria"][0]["evidence"] = [quote]

        result = summarize_writing_analysis(
            analysis,
            "Built APIs, improved reliability.",
        )

        assert result["score"] is None
        assert result["status"] == "invalid_evidence"


def test_duplicate_criteria():
    analysis = make_analysis()

    analysis["criteria"][1]["name"] = "sentence_variation"

    result = summarize_writing_analysis(
        analysis,
        "Actual resume content",
    )

    assert result["score"] is None
    assert result["status"] == "invalid_criteria"

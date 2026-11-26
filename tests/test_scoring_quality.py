from app.services.jev.scoring_quality_service import audit_scoring_quality


def test_quality_audit_flags_review_conditions() -> None:
    scored = {
        "evaluation": {
            "raw_answers": {
                "answers": {
                    "skill_0": {"choice": "not_demonstrated"},
                    "experience_relevance_0": {
                        "choice": "unclear",
                        "confidence": 0.4,
                    },
                    "functional_alignment": {"score": 1, "confidence": 0.3},
                    "scope_alignment": {"score": 1},
                    "domain_alignment": {"score": 1},
                },
                "skill_question_map": {
                    "skill_0": {
                        "skill": "Python",
                        "category": "required",
                    },
                },
                "experience_question_map": {
                    "experience_relevance_0": 0,
                },
            },
        },
    }
    evidence_audit = {
        "evidence_count": 1,
        "unsupported_count": 1,
    }
    structured_resume = {
        "skills": ["Python"],
        "experience": [],
    }

    result = audit_scoring_quality(
        scored,
        evidence_audit,
        structured_resume,
    )

    assert result["review_required"] is True
    assert result["flags"] == [
        "NO_JEV_EXPLANATIONS",
        "UNSUPPORTED_EVIDENCE",
        "NO_STRUCTURED_EXPERIENCE",
        "LOW_CONFIDENCE_EXPERIENCE_RELEVANCE_0",
        "LOW_CONFIDENCE_FUNCTIONAL_ALIGNMENT",
        "ALL_JOB_SKILLS_NOT_DEMONSTRATED",
    ]

from app.services.jev.jev_scoring_service import calculate_jev_score


def test_known_jev_result() -> None:
    jev_result = {
        "model": "jev-1.14.0",
        "usage": {},
        "skill_question_map": {
            "skill_0": {
                "skill": "numpy",
                "category": "required",
            },
            "skill_1": {
                "skill": "pandas",
                "category": "required",
            },
            "skill_2": {
                "skill": "seaborn",
                "category": "optional",
            },
        },
        "experience_question_map": {
            "experience_relevance_0": 0,
        },
        "answers": {
            "skill_0": {
                "choice": "not_demonstrated",
                "confidence": 1,
            },
            "skill_1": {
                "choice": "not_demonstrated",
                "confidence": 1,
            },
            "skill_2": {
                "choice": "not_demonstrated",
                "confidence": 1,
            },
            "experience_relevance_0": {
                "choice": "relevant",
                "confidence": 1,
            },
            "functional_alignment": {
                "score": 2,
                "confidence": 1,
            },
            "scope_alignment": {
                "score": 3,
                "confidence": 1,
            },
            "domain_alignment": {"score": 1, "confidence": 1},
        },
    }

    experience_result = {
        "relevant_years": 2.0,
        "minimum_years": 2.0,
        "maximum_years": 5.0,
        "score": 15,
        "max_score": 15,
        "relevant_roles": [{"role": "Engineer", "company": "Acme"}],
        "excluded_roles": [],
    }
    scored = calculate_jev_score(jev_result, experience_result)

    assert scored["final_score"]["score"] == 34.25
    assert scored["evaluation"]["criteria"]["required_skills"]["score"] == 0
    assert scored["evaluation"]["criteria"]["optional_skills"]["score"] == 0
    assert scored["evaluation"]["criteria"]["experience"]["base_score"] == 15
    assert (
        scored["evaluation"]["criteria"]["functional_alignment"]["base_score"]
        == 7
    )
    assert (
        scored["evaluation"]["criteria"]["scope_alignment"]["base_score"]
        == 10.5
    )
    assert (
        scored["evaluation"]["criteria"]["domain_alignment"]["base_score"]
        == 1.75
    )


def test_missing_minimum_marks_experience_not_applicable() -> None:
    scored = calculate_jev_score(
        {
            "skill_question_map": {},
            "experience_question_map": {},
            "answers": {
                "functional_alignment": {"score": 2},
                "scope_alignment": {"score": 2},
                "domain_alignment": {"score": 2},
            },
        },
        {
            "relevant_years": 2.0,
            "minimum_years": None,
            "maximum_years": None,
            "score": None,
            "max_score": 15,
            "relevant_roles": [],
            "excluded_roles": [],
        },
    )

    experience = scored["evaluation"]["criteria"]["experience"]
    assert experience["status"] == "not_applicable"
    assert experience["relevant_years"] == 2.0
    assert scored["final_score"]["score"] == 50

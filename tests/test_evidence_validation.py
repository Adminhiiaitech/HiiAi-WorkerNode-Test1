from app.services.jev.evidence_validation_service import validate_resume_evidence


def test_valid_evidence() -> None:
    original = (
        "Senior Python Developer at Clearwater Technologies. "
        "Implemented Python services for a logistics team."
    )
    structured = {
        "experience": [
            {
                "evidence": [
                    "Implemented Python services for a logistics team."
                ]
            }
        ],
        "projects": [],
    }

    result = validate_resume_evidence(structured, original)

    assert result["evidence_count"] == 1
    assert result["verified_count"] == 1
    assert result["unsupported_count"] == 0


def test_whitespace_normalized_evidence() -> None:
    result = validate_resume_evidence(
        {
            "experience": [
                {"evidence": ["Implemented  Python\nservices"]}
            ],
            "projects": [],
        },
        "Implemented Python services",
    )

    assert result["verified_count"] == 1
    assert result["unsupported_count"] == 0


def test_unsupported_evidence() -> None:
    original = "Python Developer with FastAPI experience."
    structured = {
        "experience": [
            {
                "evidence": [
                    "Developed advanced NumPy machine-learning systems."
                ]
            }
        ],
        "projects": [],
    }

    result = validate_resume_evidence(structured, original)

    assert result["unsupported_count"] == 1
    assert result["verified_count"] == 0

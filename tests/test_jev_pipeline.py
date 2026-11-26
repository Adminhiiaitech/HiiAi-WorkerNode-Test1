import asyncio
from unittest.mock import AsyncMock, patch

from app.services.jev import jev_pipeline


def test_unsupported_evidence_is_removed_before_jev_call() -> None:
    structured_resume = {
        "skills": ["Python"],
        "experience": [
            {
                "role": "Developer",
                "start_date": "2020-01",
                "end_date": "2020-12",
                "evidence": [
                    "Built Python services",
                    "Invented unsupported achievement",
                ],
            }
        ],
        "projects": [
            {
                "name": "Project",
                "evidence": ["Built API project"],
            }
        ],
    }
    jev_result = {
        "model": "jev-test",
        "usage": {},
        "skill_question_map": {},
        "experience_question_map": {
            "experience_relevance_0": 0,
        },
        "answers": {
            "experience_relevance_0": {"choice": "relevant"},
            "functional_alignment": {"score": 2},
            "scope_alignment": {"score": 2},
            "domain_alignment": {"score": 2},
        },
    }
    combined_resume = {
        "resume_data": structured_resume,
        "writing_analysis": {
            "status": "evaluated",
            "authorship": "undetermined",
            "criteria": [
                {
                    "name": name,
                    "score": 5,
                    "observation": "Example observation",
                    "evidence": [],
                }
                for name in (
                    "sentence_variation",
                    "language_predictability",
                    "writing_consistency",
                    "repetition",
                    "personal_writing_characteristics",
                )
            ],
        },
    }

    async def run_pipeline():
        with (
            patch.object(
                jev_pipeline,
                "structure_resume_with_gemini",
                new=AsyncMock(return_value=combined_resume),
            ),
            patch.object(
                jev_pipeline,
                "call_jev_api",
                new=AsyncMock(return_value=jev_result),
            ) as call_jev,
            patch.object(
                jev_pipeline,
                "calculate_jev_score",
                return_value={
                    "final_score": {"score": 50.0},
                    "evaluation": {
                        "strengths": [],
                        "gaps": [],
                        "raw_answers": jev_result,
                    },
                },
            ) as calculate_score,
        ):
            result = await jev_pipeline.evaluate_resume_jev(
                [
                    {
                        "name": "resume.txt",
                        "text": "Built Python services. Built API project.",
                        "stats": {"authenticity_quotient": 90},
                    }
                ],
                "job description",
                minimum_experience_years=1,
                maximum_experience_years=2,
            )
            call_jev.assert_awaited_once()
            calculate_score.assert_called_once()
            assert calculate_score.call_args.args[1]["score"] == 15
            sent_resume = call_jev.await_args.args[0]
            assert sent_resume["experience"][0]["evidence"] == [
                "Built Python services"
            ]
            assert sent_resume["projects"][0]["evidence"] == [
                "Built API project"
            ]
            assert structured_resume["experience"][0]["evidence"] == [
                "Built Python services",
                "Invented unsupported achievement",
            ]
            assert (
                result["results"][0]["detailed_assessment"]["evidence_audit"]
                == {
                    "evidence_count": 3,
                    "verified_count": 2,
                    "unsupported_count": 1,
                }
            )

    asyncio.run(run_pipeline())

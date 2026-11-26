from typing import List, Literal
from pydantic import BaseModel, ConfigDict


class CriterionAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: float
    max_score: float
    evidence: List[str]
    gaps: List[str]


class CriteriaAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    technical_skills: CriterionAssessment
    relevant_experience: CriterionAssessment
    role_relevance: CriterionAssessment
    education: CriterionAssessment
    preferred_skills: CriterionAssessment


class MandatoryRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    status: Literal[
        "met",
        "not_met",
        "not_found",
        "unclear"
    ]
    evidence: str


class ResumeAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    criteria: CriteriaAssessment
    mandatory_requirements: List[MandatoryRequirement]
    strengths: List[str]
    gaps: List[str]
    
    
CRITERION_MAX_SCORES = {
    "technical_skills": 40,
    "relevant_experience": 25,
    "role_relevance": 15,
    "education": 10,
    "preferred_skills": 10,
}

def calculate_total_score(assessment: ResumeAssessment) -> int:

    criteria = assessment.criteria

    values = {
        "technical_skills": criteria.technical_skills,
        "relevant_experience": criteria.relevant_experience,
        "role_relevance": criteria.role_relevance,
        "education": criteria.education,
        "preferred_skills": criteria.preferred_skills,
    }

    total = 0

    for name, criterion in values.items():

        expected_max = CRITERION_MAX_SCORES[name]

        if criterion.max_score != expected_max:
            raise ValueError(
                f"{name}: expected max_score={expected_max}, "
                f"got {criterion.max_score}"
            )

        if criterion.score < 0 or criterion.score > expected_max:
            raise ValueError(
                f"{name}: score {criterion.score} "
                f"is outside 0-{expected_max}"
            )

        total += criterion.score

    return round(total)


ASSESSMENT_JSON_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "criteria",
        "mandatory_requirements",
        "strengths",
        "gaps"
    ],
    "properties": {
        "criteria": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "technical_skills",
                "relevant_experience",
                "role_relevance",
                "education",
                "preferred_skills"
            ],
            "properties": {
                "technical_skills": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "score",
                        "max_score",
                        "evidence",
                        "gaps"
                    ],
                    "properties": {
                        "score": {"type": "number"},
                        "max_score": {"type": "number"},
                        "evidence": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "gaps": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "relevant_experience": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "score",
                        "max_score",
                        "evidence",
                        "gaps"
                    ],
                    "properties": {
                        "score": {"type": "number"},
                        "max_score": {"type": "number"},
                        "evidence": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "gaps": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "role_relevance": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "score",
                        "max_score",
                        "evidence",
                        "gaps"
                    ],
                    "properties": {
                        "score": {"type": "number"},
                        "max_score": {"type": "number"},
                        "evidence": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "gaps": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "education": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "score",
                        "max_score",
                        "evidence",
                        "gaps"
                    ],
                    "properties": {
                        "score": {"type": "number"},
                        "max_score": {"type": "number"},
                        "evidence": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "gaps": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                },
                "preferred_skills": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": [
                        "score",
                        "max_score",
                        "evidence",
                        "gaps"
                    ],
                    "properties": {
                        "score": {"type": "number"},
                        "max_score": {"type": "number"},
                        "evidence": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "gaps": {
                            "type": "array",
                            "items": {"type": "string"}
                        }
                    }
                }
            }
        },

        "mandatory_requirements": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": [
                    "name",
                    "status",
                    "evidence"
                ],
                "properties": {
                    "name": {"type": "string"},
                    "status": {
                        "type": "string",
                        "enum": [
                            "met",
                            "not_met",
                            "not_found",
                            "unclear"
                        ]
                    },
                    "evidence": {"type": "string"}
                }
            }
        },

        "strengths": {
            "type": "array",
            "items": {"type": "string"}
        },

        "gaps": {
            "type": "array",
            "items": {"type": "string"}
        }
    }
}
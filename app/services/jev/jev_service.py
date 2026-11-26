import os
from typing import Any, Dict, List

import httpx
from dotenv import load_dotenv

from app.core.logger import get_logger

load_dotenv()

logger = get_logger(__name__)

SKILL_CRITERIA = {
    "matched": (
        "Clear evidence of practical use of this skill "
        "in the resume's work experience or projects."
    ),
    "partial": (
        "Some relevant or transferable evidence, "
        "but direct proficiency is not fully demonstrated."
    ),
    "not_demonstrated": (
        "Insufficient evidence that the candidate "
        "has used this skill."
    ),
}

FUNCTIONAL_LEVELS = [
    "No demonstrated functional or title alignment.",
    "Weak alignment; substantially different functions or trajectory.",
    "Partial alignment; related role or significant seniority gap.",
    "Strong alignment; same or adjacent function and appropriate trajectory.",
    "Direct alignment; target function and career trajectory clearly match.",
]

SCOPE_LEVELS = [
    "No documented scope or ownership alignment.",
    "Limited responsibility or ownership alignment.",
    "Partial match in delivery, leadership or system complexity.",
    "Strong match in ownership, leadership and complexity.",
    "Direct match across the major scope and ownership requirements.",
]

DOMAIN_LEVELS = [
    "No documented domain or environment alignment.",
    "Limited transferable domain experience.",
    "Partial match in industry or operating environment.",
    "Strong match in industry, business model or environment.",
    "Direct match across the major domain and environment requirements.",
]

RELEVANCE_CRITERIA = {
    "relevant": (
        "Documented professional work directly or substantially "
        "transferable to the JD's target function and responsibilities."
    ),
    "not_relevant": (
        "Documented professional work does not meaningfully "
        "match the JD's target function or responsibilities."
    ),
    "unclear": (
        "Insufficient evidence to determine whether this "
        "employment period is relevant."
    ),
}


async def call_jev_api(
    structured_resume: Dict[str, Any],
    job_description: str,
    required_skills: List[str],
    optional_skills: List[str],
) -> Dict[str, Any]:
    api_key = os.getenv("TYPESAFE_API_KEY")
    if not api_key:
        raise RuntimeError("TYPESAFE_API_KEY is not configured")
    if any(not isinstance(skill, str) or not skill.strip() for skill in (
        required_skills + optional_skills
    )):
        raise ValueError("JEV skills must be non-empty strings")

    api_url = os.getenv("JEV_API_URL", "https://api.typesafe.ai/v1/systemone")
    model = os.getenv("JEV_MODEL", "jev-latest")
    all_skills = (
        [("required", skill) for skill in required_skills]
        + [("optional", skill) for skill in optional_skills]
    )

    questions = {}
    skill_question_map = {}
    for index, (category, skill) in enumerate(all_skills):
        question_id = f"skill_{index}"
        questions[question_id] = {
            "type": "choice",
            "instructions": (
                f"Assess whether the candidate demonstrates the skill "
                f"'{skill}'. Use only documented resume evidence. Do not "
                "infer skills from job requirements. If evidence is missing, "
                "select not_demonstrated."
            ),
            "criteria": SKILL_CRITERIA,
        }
        skill_question_map[question_id] = {
            "skill": skill,
            "category": category,
        }

    experience_question_map = {}
    for index, _ in enumerate(
        structured_resume.get("experience", [])
    ):
        question_id = f"experience_relevance_{index}"
        questions[question_id] = {
            "type": "choice",
            "instructions": (
                f"Evaluate employment record at resume.experience[{index}] "
                "against the target job description. Determine whether the "
                "documented professional duties are directly relevant or "
                "substantially transferable. Consider responsibilities, "
                "actual work, technologies and role context. Do not reject "
                "a relevant role solely because its job title or programming "
                "language differs. Do not calculate years or score experience "
                "duration. Do not penalize missing required or optional skills "
                "again; those are assessed separately. Select unclear when "
                "evidence is insufficient."
            ),
            "criteria": RELEVANCE_CRITERIA,
        }
        experience_question_map[question_id] = index

    questions["functional_alignment"] = {
        "type": "score",
        "instructions": (
            "Compare the candidate's complete employment history with the "
            "target job description. Assess functional role similarity, "
            "documented job titles, seniority and career progression. Consider "
            "lateral or upward trajectory and whether the candidate's work "
            "demonstrates the target function. Use only documented evidence; "
            "do not infer alignment from a title alone or penalize missing "
            "skills assessed separately."
        ),
        "criteria": FUNCTIONAL_LEVELS,
    }
    questions["scope_alignment"] = {
        "type": "score",
        "instructions": (
            "Compare the documented scope and ownership in the candidate's "
            "employment history with the target job description. Assess "
            "responsibility for projects, architecture, delivery, teams, "
            "budgets and system scale only where documented. Do not infer "
            "ownership, leadership or complexity from a title or technology "
            "name alone. Use only documented evidence."
        ),
        "criteria": SCOPE_LEVELS,
    }
    questions["domain_alignment"] = {
        "type": "score",
        "instructions": (
            "Compare the candidate's documented industry and operating "
            "environment with the target job description. Consider industry, "
            "business model, organization type and regulatory exposure only "
            "when explicitly supported by the resume. Do not infer an "
            "industry or regulatory standard from technology names alone. "
            "Use only documented evidence."
        ),
        "criteria": DOMAIN_LEVELS,
    }

    payload = {
        "model": model,
        "state": {
            "resume": structured_resume,
            "job": {
                "description": job_description,
                "required_skills": required_skills,
                "optional_skills": optional_skills,
            },
        },
        "questions": questions,
    }

    logger.info("Calling JEV with %s skill questions", len(all_skills))
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            api_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        response.raise_for_status()
        result = response.json()

    if not isinstance(result, dict):
        raise ValueError("JEV returned an invalid response object")
    answers = result.get("answers")
    if not isinstance(answers, dict):
        raise ValueError("JEV returned no valid answers")

    missing = [question_id for question_id in questions if question_id not in answers]
    if missing:
        raise ValueError(f"JEV missing answers: {missing}")

    logger.info("JEV evaluation completed")
    return {
        "model": result.get("model"),
        "answers": answers,
        "skill_question_map": skill_question_map,
        "experience_question_map": experience_question_map,
        "usage": result.get("usage", {}),
    }

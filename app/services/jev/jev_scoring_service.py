from decimal import Decimal, ROUND_HALF_UP
from math import isfinite
from typing import Any, Dict, List, Optional

WEIGHTS = {
    "required_skills": 40,
    "optional_skills": 10,
    "experience": 15,
    "functional_alignment": 14,
    "scope_alignment": 14,
    "domain_alignment": 7,
}

SKILL_VALUES = {
    "matched": 1.0,
    "partial": 0.5,
    "not_demonstrated": 0.0,
}

MAX_LEVEL = 4
OPTIONAL_SKILL_TARGET_CAP = 3


def round_score(value: float) -> float:
    return float(
        Decimal(str(value)).quantize(
            Decimal("0.01"),
            rounding=ROUND_HALF_UP,
        )
    )


def _validate_text_list(value: Any, question_id: str, field: str) -> List[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(
            f"Invalid JEV {field} for {question_id}: expected a list of strings"
        )
    return value


def _validate_skill_answer(
    answers: Dict[str, Any],
    question_id: str,
) -> Dict[str, Any]:
    answer = answers.get(question_id)
    if not isinstance(answer, dict):
        raise ValueError(f"Invalid JEV answer for {question_id}: expected an object")

    choice = answer.get("choice")
    if not isinstance(choice, str) or choice not in SKILL_VALUES:
        raise ValueError(f"Invalid JEV choice for {question_id}: {choice!r}")

    confidence = answer.get("confidence")
    if confidence is not None and (
        isinstance(confidence, bool)
        or not isinstance(confidence, (int, float))
        or not 0 <= confidence <= 1
    ):
        raise ValueError(f"Invalid JEV confidence for {question_id}: {confidence!r}")

    evidence = _validate_text_list(
        answer.get("evidence", []),
        question_id,
        "evidence",
    )
    gaps = _validate_text_list(
        answer.get("gaps", []),
        question_id,
        "gaps",
    )
    return {
        "choice": choice,
        "confidence": confidence,
        "evidence": evidence,
        "gaps": gaps,
    }


def _validate_level_answer(
    answers: Dict[str, Any],
    question_id: str,
) -> Dict[str, Any]:
    answer = answers.get(question_id)
    if not isinstance(answer, dict):
        raise ValueError(f"Invalid JEV answer for {question_id}: expected an object")

    score = answer.get("score")
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not 0 <= score <= MAX_LEVEL
    ):
        raise ValueError(f"Invalid JEV score for {question_id}: {score!r}")

    evidence = _validate_text_list(
        answer.get("evidence", []),
        question_id,
        "evidence",
    )
    gaps = _validate_text_list(
        answer.get("gaps", []),
        question_id,
        "gaps",
    )
    return {"score": score, "evidence": evidence, "gaps": gaps}


def _calculate_level_score(
    answers: Dict[str, Any],
    question_id: str,
    maximum: int,
) -> tuple[float, List[str], List[str], float]:
    answer = _validate_level_answer(answers, question_id)
    raw_score = round_score(answer["score"] / MAX_LEVEL * maximum)
    return raw_score, answer["evidence"], answer["gaps"], answer["score"]


def _calculate_skill_category(
    answers: Dict[str, Any],
    question_map: Dict[str, Any],
    category: str,
    maximum: int,
) -> tuple[Optional[float], List[Dict[str, Any]], List[str], List[str]]:
    skills = [
        (question_id, info)
        for question_id, info in question_map.items()
        if info["category"] == category
    ]
    if not skills:
        return None, [], [], []

    if category == "optional":
        target_cap = min(len(skills), OPTIONAL_SKILL_TARGET_CAP)
        points_per_skill = maximum / target_cap
    else:
        points_per_skill = maximum / len(skills)

    total = 0.0
    details = []
    evidence = []
    gaps = []

    for question_id, info in skills:
        answer = _validate_skill_answer(answers, question_id)
        obtained = points_per_skill * SKILL_VALUES[answer["choice"]]
        total += obtained
        evidence.extend(answer["evidence"])
        gaps.extend(answer["gaps"])
        details.append(
            {
                "skill": info["skill"],
                "decision": answer["choice"],
                "obtained": round_score(obtained),
                "maximum": round_score(points_per_skill),
                "confidence": answer["confidence"],
                "evidence": answer["evidence"],
                "gaps": answer["gaps"],
            }
        )
    if category == "optional":
        total = min(total, maximum)

    return (
        round_score(total),
        details,
        list(dict.fromkeys(evidence)),
        list(dict.fromkeys(gaps)),
    )


def calculate_jev_score(
    jev_result: Dict[str, Any],
    experience_result: Dict[str, Any],
) -> Dict[str, Any]:
    if not isinstance(jev_result, dict):
        raise ValueError("Invalid JEV response: expected an object")
    if not isinstance(experience_result, dict):
        raise ValueError("Invalid experience result: expected an object")

    answers = jev_result.get("answers")
    question_map = jev_result.get("skill_question_map")
    experience_question_map = jev_result.get("experience_question_map", {})
    if not isinstance(answers, dict):
        raise ValueError("Invalid JEV response: answers must be an object")
    if not isinstance(question_map, dict):
        raise ValueError("Invalid JEV response: skill_question_map must be an object")
    if not isinstance(experience_question_map, dict):
        raise ValueError(
            "Invalid JEV response: experience_question_map must be an object"
        )
    if any(not isinstance(question_id, str) for question_id in experience_question_map):
        raise ValueError("Invalid JEV experience question map")

    for question_id, info in question_map.items():
        if (
            not isinstance(question_id, str)
            or not isinstance(info, dict)
            or not isinstance(info.get("skill"), str)
            or not info["skill"].strip()
            or info.get("category") not in {"required", "optional"}
        ):
            raise ValueError("Invalid JEV skill question map")

    expected_question_ids = (
        set(question_map)
        | set(experience_question_map)
        | {
            "functional_alignment",
            "scope_alignment",
            "domain_alignment",
        }
    )
    if set(answers) != expected_question_ids:
        missing = sorted(expected_question_ids - set(answers))
        unexpected = sorted(set(answers) - expected_question_ids)
        raise ValueError(
            f"JEV answers do not match questions; missing={missing}, "
            f"unexpected={unexpected}"
        )

    required_score, required_details, required_evidence, required_gaps = (
        _calculate_skill_category(
            answers,
            question_map,
            "required",
            WEIGHTS["required_skills"],
        )
    )
    optional_score, optional_details, optional_evidence, optional_gaps = (
        _calculate_skill_category(
            answers,
            question_map,
            "optional",
            WEIGHTS["optional_skills"],
        )
    )
    experience_score = experience_result.get("score")
    relevant_years = experience_result.get("relevant_years")
    if (
        experience_score is not None
        and (
            isinstance(experience_score, bool)
            or not isinstance(experience_score, (int, float))
            or not isfinite(experience_score)
            or not 0 <= experience_score <= WEIGHTS["experience"]
        )
    ):
        raise ValueError("Invalid experience result score")
    if (
        isinstance(relevant_years, bool)
        or not isinstance(relevant_years, (int, float))
        or not isfinite(relevant_years)
        or relevant_years < 0
    ):
        raise ValueError("Invalid experience result relevant_years")

    functional_score, functional_evidence, functional_gaps, functional_level = (
        _calculate_level_score(
            answers,
            "functional_alignment",
            WEIGHTS["functional_alignment"],
        )
    )
    scope_score, scope_evidence, scope_gaps, scope_level = (
        _calculate_level_score(
            answers,
            "scope_alignment",
            WEIGHTS["scope_alignment"],
        )
    )
    domain_score, domain_evidence, domain_gaps, domain_level = (
        _calculate_level_score(
            answers,
            "domain_alignment",
            WEIGHTS["domain_alignment"],
        )
    )

    base_scores = {
        "required_skills": required_score,
        "optional_skills": optional_score,
        "experience": experience_score,
        "functional_alignment": functional_score,
        "scope_alignment": scope_score,
        "domain_alignment": domain_score,
    }
    active_weight = sum(
        WEIGHTS[name] for name, score in base_scores.items() if score is not None
    )
    if active_weight == 0:
        raise ValueError("No scorable JEV criteria available")

    evidence_by_criterion = {
        "required_skills": required_evidence,
        "optional_skills": optional_evidence,
        "experience": [f"Relevant experience: {relevant_years} years"],
        "functional_alignment": functional_evidence,
        "scope_alignment": scope_evidence,
        "domain_alignment": domain_evidence,
    }
    experience_gaps = []
    minimum_years = experience_result.get("minimum_years")
    if (
        experience_score is not None
        and isinstance(minimum_years, (int, float))
        and relevant_years < minimum_years
    ):
        experience_gaps.append(
            "Relevant experience is below the job's minimum requirement."
        )
    gaps_by_criterion = {
        "required_skills": required_gaps,
        "optional_skills": optional_gaps,
        "experience": experience_gaps,
        "functional_alignment": functional_gaps,
        "scope_alignment": scope_gaps,
        "domain_alignment": domain_gaps,
    }
    raw_levels = {
        "functional_alignment": functional_level,
        "scope_alignment": scope_level,
        "domain_alignment": domain_level,
    }

    criteria = {}
    final_score = 0.0
    for name, base_score in base_scores.items():
        if base_score is None:
            criteria[name] = {
                "score": None,
                "max_score": 0,
                "base_score": None,
                "base_max_score": WEIGHTS[name],
                "status": "not_applicable",
                "evidence": evidence_by_criterion[name],
                "gaps": gaps_by_criterion[name],
            }
            if name == "experience":
                criteria[name].update(
                    {
                        "relevant_years": relevant_years,
                        "minimum_years": experience_result.get("minimum_years"),
                        "maximum_years": experience_result.get("maximum_years"),
                        "relevant_roles": experience_result.get(
                            "relevant_roles", []
                        ),
                        "excluded_roles": experience_result.get(
                            "excluded_roles", []
                        ),
                    }
                )
            continue

        effective_maximum = WEIGHTS[name] * 100 / active_weight
        effective_score = base_score * 100 / active_weight
        final_score += effective_score
        criterion = {
            "score": round_score(effective_score),
            "max_score": round_score(effective_maximum),
            "base_score": base_score,
            "base_max_score": WEIGHTS[name],
            "evidence": evidence_by_criterion[name],
            "gaps": gaps_by_criterion[name],
        }
        if name == "experience":
            criterion.update(
                {
                    "relevant_years": relevant_years,
                    "minimum_years": experience_result.get("minimum_years"),
                    "maximum_years": experience_result.get("maximum_years"),
                    "relevant_roles": experience_result.get("relevant_roles", []),
                    "excluded_roles": experience_result.get("excluded_roles", []),
                }
            )
        if name in raw_levels:
            criterion["raw_level_score"] = raw_levels[name]
            criterion["raw_level_maximum"] = MAX_LEVEL
        criteria[name] = criterion

    all_gaps = [
        gap for criterion_gaps in gaps_by_criterion.values() for gap in criterion_gaps
    ]
    strengths = [
        f"Demonstrated {detail['skill']}"
        for category_details in (required_details, optional_details)
        for detail in category_details
        if detail["decision"] == "matched"
    ]
    return {
        "evaluation": {
            "criteria": criteria,
            "skill_details": {
                "required": required_details,
                "optional": optional_details,
            },
            "strengths": strengths,
            "gaps": list(dict.fromkeys(all_gaps)),
            "raw_answers": jev_result,
        },
        "final_score": {
            "score": round_score(final_score),
            "maximum": 100,
            "calculation_method": "jev_weighted_scoring",
        },
    }

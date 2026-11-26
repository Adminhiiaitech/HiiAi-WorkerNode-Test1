from typing import Any


def audit_scoring_quality(
    scored: dict[str, Any],
    evidence_audit: dict[str, Any],
    structured_resume: dict[str, Any],
) -> dict[str, Any]:
    flags = []
    evaluation = scored["evaluation"]
    raw_answers = evaluation["raw_answers"]["answers"]
    criteria = evaluation.get("criteria", {})
    has_explanations = any(
        criterion.get("evidence") or criterion.get("gaps")
        for criterion in criteria.values()
        if isinstance(criterion, dict)
    )
    if not has_explanations:
        flags.append("NO_JEV_EXPLANATIONS")

    if evidence_audit["unsupported_count"] > 0:
        flags.append("UNSUPPORTED_EVIDENCE")
    if evidence_audit["evidence_count"] == 0:
        flags.append("NO_EXTRACTED_EVIDENCE_QUOTES")
    if not structured_resume.get("experience"):
        flags.append("NO_STRUCTURED_EXPERIENCE")

    jev_result = evaluation["raw_answers"]
    question_ids = list(raw_answers)
    for question_id in question_ids:
        if not (
            question_id.startswith("experience_relevance_")
            or question_id
            in {
                "functional_alignment",
                "scope_alignment",
                "domain_alignment",
            }
        ):
            continue
        answer = raw_answers.get(question_id, {})
        confidence = answer.get("confidence")
        if (
            isinstance(confidence, (int, float))
            and not isinstance(confidence, bool)
            and confidence < 0.5
        ):
            flags.append(f"LOW_CONFIDENCE_{question_id.upper()}")

    skill_question_map = jev_result.get("skill_question_map", {})
    skill_answers = [
        raw_answers.get(question_id, {}).get("choice")
        for question_id in skill_question_map
    ]
    if skill_answers and all(
        decision == "not_demonstrated" for decision in skill_answers
    ):
        flags.append("ALL_JOB_SKILLS_NOT_DEMONSTRATED")

    return {
        "review_required": bool(flags),
        "flags": flags,
    }

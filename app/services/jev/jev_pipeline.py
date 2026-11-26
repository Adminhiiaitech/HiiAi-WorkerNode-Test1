from copy import deepcopy
from datetime import date
from typing import List, Optional
from app.services.jev.writing_analysis import (
    summarize_writing_analysis,
)
from app.core.logger import get_logger
from app.services.jev.resume_structuring_service import structure_resume_with_gemini
from app.services.jev.groq_structuring_service import structure_resume_with_groq
from app.services.jev.jev_service import call_jev_api
from app.services.jev.jev_scoring_service import calculate_jev_score
from app.services.jev.experience_scoring_service import (
    calculate_relevant_experience,
    resolve_ongoing_experience_dates,
)
from app.services.jev.evidence_validation_service import validate_resume_evidence
from app.services.jev.scoring_quality_service import audit_scoring_quality

logger = get_logger(__name__)


async def evaluate_resume_jev(
    files_data,
    job_description,
    jev_job_description: Optional[str] = None,
    required_skills: Optional[List[str]] = None,
    optional_skills: Optional[List[str]] = None,
    min_experience: Optional[float] = None,
    max_experience: Optional[float] = None,
):
    evaluation_date = date.today()
    if not files_data:
        raise RuntimeError("No files provided for JEV evaluation")

    resume_text = files_data[0].get("text")
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise RuntimeError("Uploaded resume is empty or unreadable")

    try:
        logger.info("Attempting Gemini resume structuring")

        combined = await structure_resume_with_gemini(resume_text)

        structuring_provider = "gemini"

    except Exception:
        logger.exception("Gemini resume structuring failed; " "trying Groq fallback")

        combined = await structure_resume_with_groq(resume_text)

        structuring_provider = "groq"

    # IMPORTANT:
    # These lines must be OUTSIDE the try/except block.

    # Extract structured resume for JEV
    structured_resume = combined["resume_data"]

    # Extract writing-pattern analysis
    writing = summarize_writing_analysis(
        combined["writing_analysis"],
        resume_text,
    )

    logger.info(
        "Writing analysis completed: " "provider=%s status=%s score=%s",
        structuring_provider,
        writing["status"],
        writing["score"],
    )

    logger.info(
        "Resume structuring completed using provider=%s",
        structuring_provider,
    )
    evidence_audit = validate_resume_evidence(
        structured_resume,
        resume_text,
    )
    logger.info(
        "Resume evidence audit: provider=%s verified=%s unsupported=%s",
        structuring_provider,
        evidence_audit["verified_count"],
        evidence_audit["unsupported_count"],
    )

    validated_resume = deepcopy(structured_resume)
    for section in ("experience", "projects"):
        items = validated_resume.get(section, [])
        for index, item in enumerate(items):
            original_evidence = item.get("evidence", [])
            unsupported = {
                record["text"]
                for record in evidence_audit["unsupported"]
                if record["section"] == section and record["index"] == index
            }
            item["evidence"] = [
                passage for passage in original_evidence if passage not in unsupported
            ]

    jev_answers = await call_jev_api(
        validated_resume,
        jev_job_description or job_description or "",
        required_skills or [],
        optional_skills or [],
    )
    experience_resume = resolve_ongoing_experience_dates(
        validated_resume,
        evaluation_date,
    )
    experience_result = calculate_relevant_experience(
        experience_resume,
        jev_answers,
        minimum_years=min_experience,
        maximum_years=max_experience,
    )
    scored = calculate_jev_score(jev_answers, experience_result)
    final_score = scored["final_score"]
    evaluation = scored["evaluation"]
    quality_audit = audit_scoring_quality(
        scored=scored,
        evidence_audit=evidence_audit,
        structured_resume=structured_resume,
    )
    logger.info(
        "JEV quality audit: review_required=%s flags=%s",
        quality_audit["review_required"],
        quality_audit["flags"],
    )

    logger.info("JEV score computed: %s", final_score["score"])

    candidate_name = str(structured_resume.get("full_name") or "").strip() or "Not Found"
    candidate_email = str(structured_resume.get("email") or "").strip() or "Not Found"
    candidate_phone = str(structured_resume.get("phone") or "").strip() or "Not Found"

    feedback_parts = [
        f"Candidate Name: {candidate_name}",
        f"Email: {candidate_email}",
        f"Mobile Number: {candidate_phone}",
    ]
    if evaluation["strengths"] or evaluation["gaps"]:
        feedback_parts.append("")
    if evaluation["strengths"]:
        feedback_parts.append("Strengths: " + "; ".join(evaluation["strengths"][:3]))
    if evaluation["gaps"]:
        feedback_parts.append("Gaps: " + "; ".join(evaluation["gaps"][:3]))
    feedback = "\n".join(feedback_parts)

    output = [
        {
            "file": files_data[0].get("name"),
            "score": final_score["score"],
            "feedback": feedback,
            "authenticityQuotient": writing["score"],
            "detailed_assessment": {
                "version": 3,
                "engine": "jev",
                "provider": "typesafe-jev",
                "resume_structuring_provider": structuring_provider,
                "model": jev_answers.get("model"),
                "usage": jev_answers.get("usage", {}),
                "evaluation": evaluation,
                "final_score": final_score,
                "evidence_audit": {
                    "evidence_count": evidence_audit["evidence_count"],
                    "verified_count": evidence_audit["verified_count"],
                    "unsupported_count": evidence_audit["unsupported_count"],
                },
                "quality_audit": quality_audit,
                "writing_analysis": writing,
            },
        }
    ]

    return {
        "status": "completed",
        "results": output,
    }

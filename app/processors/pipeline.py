import json
from app.processors.document_processor import extract_pdf_text, extract_docx_text
# from app.services.processing.stats_service import analyze_text
from app.services.ai.llm_service import call_llm, call_gemini
from app.services.ai.evaluation_selector import get_fitness_evaluation_engine
from app.services.jev.jev_pipeline import evaluate_resume_jev
from app.core.logger import get_logger
import asyncio
import math
from app.processors.assessment_schema import (
    ResumeAssessment,
    calculate_total_score,
)

logger = get_logger(__name__)


def validate_assessment(parsed):
    assessment = ResumeAssessment.model_validate(parsed)

    total = calculate_total_score(assessment)

    return assessment, total


# ----------------------------
# Helpers
# ----------------------------


def clean_json_response(text: str) -> str:
    if not text:
        return ""

    text = text.strip()

    # Remove markdown ```json ... ```
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) >= 2:
            text = parts[1]

    return text.strip()


def validate_model_results(parsed, expected_files):
    if not isinstance(parsed, list) or not parsed:
        raise ValueError("Response must be a non-empty JSON list")

    validated = []
    seen_files = set()

    for item in parsed:
        if not isinstance(item, dict):
            raise ValueError("Each result must be a JSON object")

        file_name = item.get("file")
        score = item.get("score")
        feedback = item.get("feedback")

        if not isinstance(file_name, str) or file_name not in expected_files:
            raise ValueError(f"Unknown or missing file name: {file_name!r}")

        if file_name in seen_files:
            raise ValueError(f"Duplicate result for file: {file_name}")

        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not 0 <= score <= 10
        ):
            raise ValueError(f"Invalid 0–10 score for file: {file_name}")

        if not isinstance(feedback, str):
            raise ValueError(f"Invalid feedback for file: {file_name}")

        seen_files.add(file_name)
        validated.append(
            {
                "file": file_name,
                "score": float(score),
                "feedback": feedback.strip(),
            }
        )

    return validated


async def safe_llm_parse(call_fn, messages, model_name):
    try:
        raw = await call_fn(messages)
        cleaned = clean_json_response(raw)

        if not cleaned:
            raise ValueError("Empty response")

        parsed = json.loads(cleaned)
        # return validate_model_results(parsed, expected_files)
        assessment, total_score = validate_assessment(parsed)

        return {
            "assessment": assessment.model_dump(),
            "score": total_score,
        }

    except Exception:
        logger.exception("%s scoring response failed validation", model_name)
        return None  # Allow the other provider to supply the score.


# ----------------------------
# File Processing
# ----------------------------
async def process_single_file(
    f,
    job_description,
    compute_legacy_stats=True,
):
    file_name = f["name"]
    file_type = f["type"].lower()
    content = f["content"]

    try:
        if not isinstance(content, bytes) or not content:
            raise ValueError("File is empty or its content is invalid")

        if file_type in {"application/pdf", "pdf"}:
            text = await asyncio.to_thread(extract_pdf_text, content)

        elif file_type in {
            "docx",
            "vnd.openxmlformats-officedocument.wordprocessingml.document",
        }:
            text = await asyncio.to_thread(extract_docx_text, content)

        elif file_type in {"txt", "plain", "text/plain"}:
            text = content.decode("utf-8")  # Reject invalid text encoding.

        else:
            raise ValueError(f"Unsupported file type: {file_type}")

        if not text or not text.strip():
            raise ValueError("No readable text could be extracted from the file")

        stats = None

        # if compute_legacy_stats:
        #     stats = await analyze_text(
        #         text,
        #         job_description,
        #     )

        return {
            "name": file_name,
            "text": text,
            "stats": stats,
        }

    except Exception as e:
        logger.exception("Document processing failed for file=%s", file_name)
        return {
            "error": str(e),
            "file": file_name,
        }


# ----------------------------
# Main Pipeline
# ----------------------------


async def process_pipeline(
    files_data,
    job_description,
    jev_job_description=None,
    required_skills=None,
    optional_skills=None,
    engine=None,
    min_experience=None,
    max_experience=None,
):
    
    logger.info(
        "Starting processing pipeline for %s files",
        len(files_data),
    )

    if engine is None:
        engine = get_fitness_evaluation_engine()

    results = await asyncio.gather(*[
        process_single_file(
            f,
            job_description,
            compute_legacy_stats=(engine != "jev"),
        )
        for f in files_data
    ])


    file_contents = [r for r in results if "error" not in r]
    failed = [r for r in results if "error" in r]

    logger.info(
        "Completed document extraction for %s files; %s failures",
        len(file_contents),
        len(failed),
    )

    # 🚨 IMPORTANT: avoid calling LLM with empty files
    if not file_contents:
        raise RuntimeError(
            f"Resume processing failed: no readable files. Errors: {failed}"
        )

    if engine is None:
        engine = get_fitness_evaluation_engine()
    if engine == "jev":
        logger.info(
            "Using JEV evaluation engine for %s file(s)",
            len(file_contents),
        )
        return await evaluate_resume_jev(
            file_contents,
            job_description,
            jev_job_description=jev_job_description,
            required_skills=required_skills,
            optional_skills=optional_skills,
            min_experience=min_experience,
            max_experience=max_experience,
        )

    # ----------------------------
    # LLM Messages
    # ----------------------------
    messages = [
        {
            "role": "system",
            "content": """
    You are a professional resume evaluation system.

    Evaluate the candidate strictly against the supplied job description.

    Return ONLY valid JSON matching the provided response schema.

    IMPORTANT ACCURACY RULES:

    1. Use ONLY evidence explicitly present in the resume.
    2. Do NOT invent skills, experience, technologies, certifications,
    education, responsibilities, or achievements.
    3. Do NOT assume that a related skill means another skill is present.
    4. If a skill is not mentioned, say it is not mentioned.
    5. If evidence is insufficient, use "unclear".
    6. For mandatory requirements, use:
    - "met" when the resume provides evidence
    - "not_met" only when the resume provides contradictory evidence
    - "not_found" when the requirement cannot be verified
    - "unclear" when the evidence is ambiguous
    7. Evidence must be concise and grounded in the resume.
    8. Gaps must describe missing or unclear evidence.
    9. Do not include application_id or job_id.
    10. Do not calculate a separate overall score.
    11. Score each criterion according to the supplied maximum.
    12. Return all five criteria.

    SCORING:

    technical_skills = 40
    relevant_experience = 25
    role_relevance = 15
    education = 10
    preferred_skills = 10

    The total of these criteria is 100.
    """,
        },
        {
            "role": "user",
            "content": json.dumps(
                {
                    "jobDescription": job_description,
                    "resume": {
                        "name": file_contents[0]["name"],
                        "text": file_contents[0]["text"],
                    },
                }
            ),
        },
    ]

    # ----------------------------
    # LLM Calls (SAFE)
    # ----------------------------

    logger.info("Requesting resume scoring from Groq")
    groq = await safe_llm_parse(call_llm, messages, "Groq")
    if groq:
        logger.info(
            "Groq assessment received successfully with score=%s",
            groq["score"],
        )
    else:
        logger.warning("Groq assessment was not usable")

    logger.info("Requesting resume scoring from Gemini")
    gemini = await safe_llm_parse(call_gemini, messages, "Gemini")
    if gemini:
        logger.info(
            "Gemini assessment received successfully with score=%s",
            gemini["score"],
        )
    else:
        logger.warning("Gemini assessment was not usable")

    if not groq and not gemini:
        raise RuntimeError(
            "Resume scoring failed: neither Groq nor Gemini "
            "returned a valid assessment"
        )
    # ----------------------------
    # Merge Results
    # ----------------------------

    output = []

    if groq and gemini:

        groq_score = groq["score"]
        gemini_score = gemini["score"]

        final_score = round(groq_score * 0.4 + gemini_score * 0.6)

        logger.info(
            "Merged Groq and Gemini assessments: " "groq=%s gemini=%s final=%s",
            groq_score,
            gemini_score,
            final_score,
        )

    elif groq:

        final_score = groq["score"]

        logger.warning(
            "Using Groq-only assessment: score=%s",
            final_score,
        )

    else:

        final_score = gemini["score"]

        logger.warning(
            "Using Gemini-only assessment: score=%s",
            final_score,
        )

    # ----------------------------
    # Detailed Assessment
    # ----------------------------

    detailed_assessment = {
        "version": 1,
        "providers": {
            "groq": groq["assessment"] if groq else None,
            "gemini": gemini["assessment"] if gemini else None,
        },
        "final_score": {
            "groq_weight": 0.4,
            "gemini_weight": 0.6,
            "groq_score": groq["score"] if groq else None,
            "gemini_score": gemini["score"] if gemini else None,
            "score": final_score,
        },
    }

    # ----------------------------
    # Feedback
    # ----------------------------

    selected_assessment = gemini["assessment"] if gemini else groq["assessment"]

    strengths = selected_assessment.get("strengths", [])
    gaps = selected_assessment.get("gaps", [])

    feedback_parts = []

    if strengths:
        feedback_parts.append("Strengths: " + "; ".join(strengths[:3]))

    if gaps:
        feedback_parts.append("Gaps: " + "; ".join(gaps[:3]))

    feedback = " ".join(feedback_parts)

    # ----------------------------
    # Final Application Result
    # ----------------------------

    output = [
        {
            "file": file_contents[0]["name"],
            "score": final_score,
            "feedback": feedback,
            "authenticityQuotient": file_contents[0]["stats"]["authenticity_quotient"],
            "detailed_assessment": detailed_assessment,
        }
    ]

    if not output:
        raise RuntimeError(
            "Resume scoring failed: no model returned a score for the uploaded file"
        )

    logger.info("Pipeline finished with %s output records", len(output), final_score)

    return {"status": "completed", "results": output}

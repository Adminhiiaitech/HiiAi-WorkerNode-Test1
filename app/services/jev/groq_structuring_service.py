import json
import os
from typing import Any, Dict

import httpx
from dotenv import load_dotenv

from app.core.logger import get_logger
from app.services.jev.jev_schema import (
    StructuredResume,
    CombinedResumeResponse,
)
from app.services.jev.writing_analysis import (
    WRITING_ANALYSIS_INSTRUCTIONS,
)
from app.services.jev.structuring_prompt import RESUME_EXTRACTION_RULES

load_dotenv()

logger = get_logger(__name__)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_STRUCTURING_MODEL = os.getenv(
    "GROQ_STRUCTURING_MODEL",
    "openai/gpt-oss-20b",
)


def _strict_schema(schema: dict) -> dict:
    """Make Pydantic's schema compatible with Groq strict outputs."""
    schema = dict(schema)
    schema.pop("default", None)
    schema.pop("minimum", None)
    schema.pop("maximum", None)

    if schema.get("type") == "object":
        properties = {
            key: _strict_schema(value)
            for key, value in schema.get("properties", {}).items()
        }
        schema["properties"] = properties
        schema["required"] = list(properties)
        schema["additionalProperties"] = False
    if "items" in schema:
        schema["items"] = _strict_schema(schema["items"])
    if "$defs" in schema:
        schema["$defs"] = {
            key: _strict_schema(value) for key, value in schema["$defs"].items()
        }
    return schema


def _has_useful_resume_data(resume: StructuredResume) -> bool:
    return bool(
        resume.skills or resume.experience or resume.projects or resume.education
    )


async def structure_resume_with_groq(resume_text: str) -> Dict[str, Any]:
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("Resume text is empty")
    if len(resume_text) > 60_000:
        raise ValueError("Resume text exceeds the supported limit of 60000 characters")

    schema = _strict_schema(CombinedResumeResponse.model_json_schema())
    payload = {
        "model": GROQ_STRUCTURING_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    RESUME_EXTRACTION_RULES + "\n\n" + WRITING_ANALYSIS_INSTRUCTIONS
                ),
            },
            {
                "role": "user",
                "content": (
                    "Return resume_data and writing_analysis for this text:\n\n"
                    f"{resume_text}"
                ),
            },
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "combined_resume_analysis",
                "strict": True,
                "schema": schema,
            },
        },
    }

    logger.info("Calling Groq for resume structuring")
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            json=payload,
        )
        if response.status_code >= 400:
            logger.error(
                "Groq structuring failed: HTTP %s - %s",
                response.status_code,
                response.text[:1000],
            )
        response.raise_for_status()
        response_data = response.json()

    choices = response_data.get("choices") or []
    if not choices:
        raise ValueError("Groq returned no choices for resume structuring")

    message = choices[0].get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Groq returned no structured resume content")

    combined = CombinedResumeResponse.model_validate(json.loads(content))
    structured_resume = combined.resume_data
    
    if not _has_useful_resume_data(structured_resume):
        raise ValueError("Groq returned no useful resume information")

    logger.info(
        "Groq structuring successful: skills=%s experience=%s projects=%s",
        len(structured_resume.skills),
        len(structured_resume.experience),
        len(structured_resume.projects),
    )
    return combined.model_dump()

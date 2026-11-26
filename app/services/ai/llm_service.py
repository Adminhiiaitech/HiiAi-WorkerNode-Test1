import os
from app.processors.assessment_schema import ASSESSMENT_JSON_SCHEMA
import httpx
from dotenv import load_dotenv
from langfuse import get_client

from app.core.logger import get_logger

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

logger = get_logger(__name__)
langfuse = get_client()


async def call_llm(messages):
    if not GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not configured")

    logger.info("Calling Groq chat completion with %s messages", len(messages))

    async with httpx.AsyncClient(timeout=120) as client:
        for attempt in range(3):
            try:
                logger.info("Groq request attempt=%s", attempt + 1)

                with langfuse.start_as_current_observation(
                    as_type="generation",
                    name="groq-resume-scoring",
                    model="openai/gpt-oss-20b",
                    metadata={"provider_attempt": attempt + 1},
                ) as generation:
                    resp = await client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
                        json={
                            "model": "openai/gpt-oss-20b",
                            "messages": messages,
                            "response_format": {
                                "type": "json_schema",
                                "json_schema": {
                                    "name": "resume_assessment",
                                    "strict": True,
                                    "schema": ASSESSMENT_JSON_SCHEMA,
                                },
                            },
                        },
                    )
                    resp.raise_for_status()

                    response_data = resp.json()

                    # Record provider-reported usage when it is available.
                    usage = response_data.get("usage") or {}
                    token_usage = {}
                    if isinstance(usage.get("prompt_tokens"), int):
                        token_usage["input"] = usage["prompt_tokens"]
                    if isinstance(usage.get("completion_tokens"), int):
                        token_usage["output"] = usage["completion_tokens"]
                    if token_usage:
                        generation.update(usage_details=token_usage)

                    choices = response_data.get("choices") or []
                    if not choices:
                        raise ValueError("Groq returned no choices")

                    content = choices[0].get("message", {}).get("content")
                    if not isinstance(content, str) or not content.strip():
                        raise ValueError("Groq returned empty message content")

                    generation.update(output={"valid_content": True})
                    logger.info("Groq request completed successfully")
                    return content.strip()

            except Exception:
                logger.exception(
                    "Groq request failed on attempt=%s", attempt + 1
                )
                if attempt == 2:
                    raise


async def call_gemini(messages):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    system_text = messages[0]["content"]
    user_text = messages[1]["content"]

    payload = {
        "systemInstruction": {
            "parts": [{"text": system_text}]
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_text}]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseJsonSchema": ASSESSMENT_JSON_SCHEMA,
        },
    }

    url = (
        "https://generativelanguage.googleapis.com/v1beta/"
        "models/gemini-2.5-flash:generateContent"
    )

    logger.info("Calling Gemini generateContent")

    async with httpx.AsyncClient(timeout=120) as client:
        for attempt in range(3):
            try:
                with langfuse.start_as_current_observation(
                    as_type="generation",
                    name="gemini-resume-scoring",
                    model="gemini-2.5-flash",
                    metadata={"provider_attempt": attempt + 1},
                ) as generation:
                    resp = await client.post(
                        url,
                        headers={"x-goog-api-key": GEMINI_API_KEY},
                        json=payload,
                    )
                    resp.raise_for_status()

                    response_data = resp.json()

                    usage = response_data.get("usageMetadata") or {}
                    token_usage = {}
                    if isinstance(usage.get("promptTokenCount"), int):
                        token_usage["input"] = usage["promptTokenCount"]
                    if isinstance(usage.get("candidatesTokenCount"), int):
                        token_usage["output"] = usage["candidatesTokenCount"]
                    if token_usage:
                        generation.update(usage_details=token_usage)

                    candidates = response_data.get("candidates") or []
                    if not candidates:
                        raise ValueError(
                            "Gemini returned no candidates: "
                            f"{response_data.get('promptFeedback')}"
                        )

                    candidate = candidates[0]
                    parts = candidate.get("content", {}).get("parts", [])

                    answer = "".join(
                        part["text"]
                        for part in parts
                        if isinstance(part, dict)
                        and isinstance(part.get("text"), str)
                    ).strip()

                    if not answer:
                        raise ValueError(
                            "Gemini returned no text; "
                            f"finishReason={candidate.get('finishReason')}"
                        )

                    generation.update(output={"valid_content": True})
                    logger.info("Gemini request completed successfully")
                    return answer

            except Exception:
                logger.exception(
                    "Gemini request failed on attempt=%s", attempt + 1
                )
                if attempt == 2:
                    raise
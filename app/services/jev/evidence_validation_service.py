from typing import Any


def normalize_text(value: str) -> str:
    return " ".join(value.casefold().split())


def validate_resume_evidence(
    structured_resume: dict[str, Any],
    original_text: str,
) -> dict[str, Any]:
    source = normalize_text(original_text)
    verified = []
    unsupported = []
    total = 0

    for section in ("experience", "projects"):
        items = structured_resume.get(section, [])
        if not isinstance(items, list):
            continue
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            passages = item.get("evidence", [])
            if not isinstance(passages, list):
                continue
            for passage in passages:
                if not isinstance(passage, str):
                    continue
                total += 1
                normalized = normalize_text(passage)
                record = {
                    "section": section,
                    "index": index,
                    "text": passage,
                }
                if normalized and normalized in source:
                    verified.append(record)
                else:
                    unsupported.append(record)

    return {
        "evidence_count": total,
        "verified_count": len(verified),
        "unsupported_count": len(unsupported),
        "verified": verified,
        "unsupported": unsupported,
    }

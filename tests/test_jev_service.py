import asyncio
from typing import Any, Optional

from app.services.jev import jev_service


class FakeResponse:
    def __init__(self, answers: dict[str, Any]) -> None:
        self.answers = answers

    def raise_for_status(self) -> None:
        pass

    def json(self) -> dict[str, Any]:
        return {
            "model": "jev-test",
            "answers": self.answers,
            "usage": {},
        }


class FakeClient:
    def __init__(self) -> None:
        self.payload: Optional[dict[str, Any]] = None

    async def __aenter__(self) -> "FakeClient":
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def post(
        self,
        url: str,
        headers: dict[str, str],
        json: dict[str, Any],
    ) -> FakeResponse:
        self.payload = json
        answers = {
            question_id: (
                {"choice": "relevant"}
                if question["type"] == "choice"
                else {"score": 2}
            )
            for question_id, question in json["questions"].items()
        }
        return FakeResponse(answers)


def test_call_jev_api_builds_employment_and_role_alignment_questions(
    monkeypatch: Any,
) -> None:
    client = FakeClient()
    monkeypatch.setenv("TYPESAFE_API_KEY", "test-key")
    monkeypatch.setattr(jev_service.httpx, "AsyncClient", lambda timeout: client)

    result = asyncio.run(
        jev_service.call_jev_api(
            {"experience": [{"role": "Engineer"}, {"role": "Lead"}]},
            "target role",
            ["Python"],
            [],
        )
    )

    assert result["experience_question_map"] == {
        "experience_relevance_0": 0,
        "experience_relevance_1": 1,
    }
    assert set(result["answers"]) == {
        "skill_0",
        "experience_relevance_0",
        "experience_relevance_1",
        "functional_alignment",
        "scope_alignment",
        "domain_alignment",
    }
    assert client.payload is not None
    assert client.payload["questions"]["experience_relevance_0"]["type"] == "choice"
    assert client.payload["questions"]["functional_alignment"]["type"] == "score"

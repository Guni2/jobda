"""Deterministic synthetic responses for the local Fake demo."""

import json

from pydantic import BaseModel


def demo_handler(system: str, user: str, schema: type[BaseModel]) -> BaseModel:
    if schema.__name__ == "JobPostingLLM":
        fields = json.loads(user)["fields"]
        body = fields.get("body", "")
        return schema.model_validate(
            {
                "company": fields.get("company", "합성 회사"),
                "title": fields.get("title", "개발자"),
                "job_category": "백엔드",
                "location_text": "서울 강남구" if "강남" in body else None,
                "career_type": "무관",
                "career_min": None,
                "career_max": None,
                "education": None,
                "employment_type": "정규직",
                "salary_text": None,
                "required_skills": ["Python"],
                "preferred_skills": [],
                "responsibilities": body,
                "requirements": "Python",
                "preferences": "",
                "deadline": None,
            }
        )
    return schema.model_validate_json(user)

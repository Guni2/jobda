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
    if schema.__name__ == "RouteOut":
        message = json.loads(user)["message"]
        route = (
            "faq"
            if any(w in message for w in ("서류", "출처", "저장", "마감", "기준"))
            else "recommend"
            if any(w in message for w in ("추천", "개발", "신입", "강남", "Python", "파이썬"))
            else "smalltalk"
            if any(w in message for w in ("안녕", "고마워"))
            else "out_of_scope"
        )
        return schema.model_validate({"route": route, "confidence": 1.0})
    if schema.__name__ == "SlotsLLM":
        import re

        message = json.loads(user)["message"]
        years = re.search(r"(\d+)년", message)
        return schema.model_validate(
            {
                "job_category": "백엔드" if "백엔드" in message else None,
                "location": "강남" if "강남" in message else None,
                "career_years": 0 if "신입" in message else int(years[1]) if years else None,
                "skills": ["Python"] if "Python" in message or "파이썬" in message else [],
                "employment_type": "정규직" if "정규직" in message else None,
                "exclude_shown": "다른" in message or "제외" in message,
            }
        )
    if schema.__name__ == "AnswerOut":
        jobs = json.loads(user)["jobs"]
        return schema.model_validate(
            {
                "answer_text": "조건을 바탕으로 찾은 공고예요.",
                "follow_up": "",
                "no_match": False,
                "job_ids": [j["id"] for j in jobs],
                "reasons": [
                    {"job_id": j["id"], "reason": "입력하신 조건과 공고 내용을 비교했어요."} for j in jobs
                ],
            }
        )
    if schema.__name__ == "SmalltalkOut":
        return schema.model_validate({"answer_text": "안녕하세요! 어떤 직무를 찾고 계세요?"})
    return schema.model_validate_json(user)

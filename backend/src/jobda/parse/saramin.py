"""Convert API metadata into the existing detail-field contract (no detail requests)."""

from datetime import datetime, timedelta, timezone
from typing import Any

KST = timezone(timedelta(hours=9))


def _date(value: Any) -> str:
    if value in (None, ""):
        return ""
    return datetime.fromtimestamp(int(value), KST).strftime("%Y-%m-%d")


def fields_from_api(job: dict[str, Any]) -> dict[str, str]:
    position = job.get("position", {})
    close = job.get("close-type", {})
    code = str(close.get("code", "1"))
    deadline = {"2": "채용시", "3": "상시", "4": "수시"}.get(code)
    values = {
        "직무": position.get("job-code", {}).get("name", ""),
        "근무지": position.get("location", {}).get("name", ""),
        "고용형태": position.get("job-type", {}).get("name", ""),
        "경력": position.get("experience-level", {}).get("name", ""),
        "학력": position.get("required-education-level", {}).get("name", ""),
        "급여": job.get("salary", {}).get("name", ""),
        "키워드": job.get("keyword", ""),
    }
    return {
        "company": str(job.get("company", {}).get("detail", {}).get("name", "")),
        "title": str(position.get("title", "")),
        "location": str(values["근무지"]),
        "posted_at": _date(job.get("posting-timestamp")),
        "deadline": deadline if deadline is not None else _date(job.get("expiration-timestamp")),
        "body": "\n".join(f"{label}: {value}" for label, value in values.items() if value),
    }

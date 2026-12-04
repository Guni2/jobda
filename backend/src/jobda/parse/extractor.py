import json

from jobda.crawl.xpath import apply_xpath

REQUIRED_FIELDS = ("company", "title")
TEXT_FIELDS = ("company", "title", "location", "posted_at", "deadline", "body")


def extract_fields(
    html: str, fields: dict[str, str], frame_html: str | None = None
) -> tuple[dict[str, str], list[str]]:
    extracted = {
        name: "\n".join(apply_xpath(
            (frame_html or "<html></html>") if name == "body" and fields.get("body_frame") else html, xpath
        )) for name, xpath in fields.items() if name in TEXT_FIELDS
    }
    if not extracted.get("location") and fields.get("location") and frame_html:
        extracted["location"] = "\n".join(apply_xpath(frame_html, fields["location"]))
    for name in REQUIRED_FIELDS:
        fallback = fields.get(f"{name}_fallback")
        if fallback and not extracted.get(name):
            extracted[name] = "\n".join(apply_xpath(html, fallback))
    # Some detail layouts omit the application section. Read exact dates from the
    # saved JobPosting metadata; never infer a year from a shortened display date.
    for script in apply_xpath(html, "//script[@type='application/ld+json']/text()"):
        try:
            data = json.loads(script)
        except (ValueError, TypeError):
            continue
        if not isinstance(data, dict) or data.get("@type") != "JobPosting":
            continue
        for name, key in (("posted_at", "datePosted"), ("deadline", "validThrough")):
            if name in fields and not extracted.get(name) and isinstance(data.get(key), str):
                extracted[name] = data[key]
    missing = [name for name in extracted if not extracted[name]]
    for name in REQUIRED_FIELDS:
        if name not in extracted:
            missing.append(name)
    return extracted, missing

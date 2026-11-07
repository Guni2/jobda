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
    missing = [name for name in extracted if not extracted[name]]
    for name in REQUIRED_FIELDS:
        if name not in extracted:
            missing.append(name)
    return extracted, missing

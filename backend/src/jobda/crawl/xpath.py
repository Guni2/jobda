import re
from hashlib import sha1
from urllib.parse import urljoin

from lxml import html as lxml_html


def apply_xpath(html: str, xpath: str) -> list[str]:
    result = lxml_html.fromstring(html).xpath(xpath)
    values = result if isinstance(result, list) else [result]
    output: list[str] = []
    for value in values:
        if isinstance(value, lxml_html.HtmlElement):
            text = " ".join(value.text_content().split())
        else:
            text = str(value).strip()
        if text:
            output.append(text)
    return output


def extract_links(html: str, xpath: str, base_url: str) -> list[str]:
    result = lxml_html.fromstring(html).xpath(xpath)
    output: list[str] = []
    for value in result if isinstance(result, list) else [result]:
        href = value.get("href", "") if isinstance(value, lxml_html.HtmlElement) else str(value)
        if href.strip():
            url = urljoin(base_url, href.strip())
            if url not in output:
                output.append(url)
    return output


def extract_source_id(url: str, site_name: str) -> str:
    # TODO(verify-docs): Verify source URL formats against real sites in Task 21.
    patterns = {"사람인": r"rec_idx=(\d+)", "잡코리아": r"/Recruit/GI_Read/(\d+)"}
    pattern = patterns.get(site_name)
    match = re.search(pattern, url) if pattern else None
    return match.group(1) if match else sha1(url.encode()).hexdigest()[:16]

import json
from copy import deepcopy
from pathlib import Path

import pytest


def job():
    return json.loads(
        Path(__file__).with_name("fixtures").joinpath("saramin_job_search.json").read_text(encoding="utf-8")
    )["jobs"]["job"][0]


def test_api_fields():
    from jobda.parse.saramin import fields_from_api

    fields = fields_from_api(job())
    assert fields["company"] == "테스트 회사"
    assert fields["title"] == "Python 개발자"
    assert fields["posted_at"] == "1970-01-01"
    assert fields["deadline"] == "1970-01-02"
    for value in ["백엔드", "서울 > 관악구", "정규직", "신입", "학력무관", "회사내규", "Python,SQL"]:
        assert value in fields["body"]


@pytest.mark.parametrize("code,name", [("2", "채용시"), ("3", "상시"), ("4", "수시")])
def test_close_type(code, name):
    from jobda.parse.saramin import fields_from_api

    payload = deepcopy(job())
    payload["close-type"] = {"code": code, "name": name}
    payload["posting-timestamp"] = "1704124800"
    fields = fields_from_api(payload)
    assert fields["deadline"] == name
    assert fields["posted_at"] == "2024-01-02"

from pathlib import Path

import pytest

from jobda.refine.regions import RegionNormalizer


def test_regions():
    n = RegionNormalizer.from_csv(Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv"))
    assert n.normalize("판교") == ("경기", "성남시 분당구")
    assert n.normalize("서울특별시 강남구 테헤란로") == ("서울", "강남구")
    assert n.normalize("서울 전체") == ("서울", None)
    assert n.normalize("화성(행성)") == (None, None)
    assert n.normalize("강남 백엔드") == ("서울", "강남구")
    assert n.normalize("대전광역시 유성구") == ("대전", "유성구")
    assert n.normalize("서울 송파구") == ("서울", "송파구")


@pytest.mark.parametrize("text,expected", [
    ("Seoul", ("서울", None)),
    ("Gangnam", ("서울", "강남구")),
    ("SEOUL Gangnam-gu", ("서울", "강남구")),
    ("Gangnam, Seoul", ("서울", "강남구")),
    ("Pangyo", ("경기", "성남시 분당구")),
    ("Busan", ("부산", None)),
    ("Seoulish", (None, None)),
    ("GangnamStyle", (None, None)),
])
def test_english_region_names(text, expected):
    n = RegionNormalizer.from_csv(Path("../data/ref/regions.csv"), Path("../data/ref/region_aliases.csv"))
    assert n.normalize(text) == expected

import csv
import re
from pathlib import Path

SIDO_NAMES = {
    "서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구", "인천광역시": "인천",
    "광주광역시": "광주", "대전광역시": "대전", "울산광역시": "울산", "세종특별자치시": "세종",
    "경기도": "경기", "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남",
    "전북특별자치도": "전북", "전라남도": "전남", "경상북도": "경북", "경상남도": "경남",
    "제주특별자치도": "제주",
}


class RegionNormalizer:
    def __init__(self, regions: list[dict[str, str]], aliases: list[dict[str, str]]) -> None:
        self.regions = sorted(regions, key=lambda r: len(r["sigungu"]), reverse=True)
        self.aliases = sorted(aliases, key=lambda r: len(r["alias"]), reverse=True)

    @classmethod
    def from_csv(cls, regions: Path, aliases: Path) -> "RegionNormalizer":
        def read(path: Path) -> list[dict[str, str]]:
            with path.open(encoding="utf-8-sig") as f:
                return list(csv.DictReader(line for line in f if not line.startswith("#")))
        return cls(read(regions), read(aliases))

    def normalize(self, text: str) -> tuple[str | None, str | None]:
        for full, short in SIDO_NAMES.items():
            text = text.replace(full, short)
        for row in self.aliases:
            if re.search(r"(?<![가-힣])" + re.escape(row["alias"]) + r"(?![가-힣])", text):
                return row["sido"], row["sigungu"] or None
        for row in self.regions:
            if row["sigungu"] and re.search(
                re.escape(row["sido"]) + r"\s+" + re.escape(row["sigungu"]) + r"(?![가-힣])", text
            ):
                return row["sido"], row["sigungu"]
        for sido in SIDO_NAMES.values():
            if re.search(r"(?<![가-힣])" + sido + r"(?![가-힣])", text):
                return sido, None
        return None, None

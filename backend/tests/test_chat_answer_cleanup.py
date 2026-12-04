from jobda.chat.service import fix_count, plain_reason


def test_summary_count_matches_the_cards_shown() -> None:
    summary = "**5개**의 공고가 있습니다. 경력 **3년** 이상입니다."
    assert fix_count(summary, 2) == "**2개**의 공고가 있습니다. 경력 **3년** 이상입니다."
    assert fix_count("백엔드 공고 3건, 4 곳", 1) == "백엔드 공고 1건, 1 곳"


def test_reasons_drop_markdown_emphasis() -> None:
    reason = "경력 3년 이상으로 **4년차** 조건에 맞아요. `서울`"
    assert plain_reason(reason) == "경력 3년 이상으로 4년차 조건에 맞아요. 서울"

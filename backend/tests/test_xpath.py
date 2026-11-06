from jobda.crawl.xpath import apply_xpath, extract_links, extract_source_id


def test_text_normalized():
    assert apply_xpath("<div><h1> 백엔드\n  개발자 </h1></div>", "//h1") == ["백엔드 개발자"]


def test_links_absolute_and_deduped():
    html = '<a class="t" href="/zf_user/jobs/relay/view?rec_idx=1">x</a>' * 2
    assert extract_links(html, "//a[@class='t']", "https://www.saramin.co.kr/list") == [
        "https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=1"
    ]


def test_source_ids():
    assert (
        extract_source_id("https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=4821", "사람인")
        == "4821"
    )
    assert (
        extract_source_id("https://www.jobkorea.co.kr/Recruit/GI_Read/4471932?x=1", "잡코리아") == "4471932"
    )
    assert len(extract_source_id("https://x/y", "사람인")) == 16


def test_attributes_preserve_inner_spaces_and_omit_empty():
    assert apply_xpath('<a href=" a  b ">x</a><a href=" "></a>', "//a/@href") == ["a  b"]

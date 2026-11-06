from hashlib import sha1

from jobda.crawl.cache import PageCache


def test_cache_ttl(tmp_path):
    t = [0.0]
    cache = PageCache(tmp_path, 24, now=lambda: t[0])
    url = "https://example.com/a"
    assert cache.get(url) is None
    path = cache.put(url, "채용공고")
    assert path.stem == sha1(url.encode()).hexdigest()
    assert cache.get(url) == "채용공고"
    t[0] = 25 * 3600
    assert cache.get(url) is None


def test_put_bytes(tmp_path):
    cache = PageCache(tmp_path, 24)
    path = cache.put_bytes("https://example.com/a.png", b"image", ".png")
    assert path.read_bytes() == b"image"

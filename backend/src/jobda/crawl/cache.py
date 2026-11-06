import os
import time
from collections.abc import Callable
from hashlib import sha1
from pathlib import Path


class PageCache:
    def __init__(self, root: Path, ttl_hours: int, now: Callable[[], float] = time.time):
        self.root = root
        self.ttl_hours = ttl_hours
        self.now = now

    def _path(self, url: str, suffix: str) -> Path:
        return self.root / (sha1(url.encode()).hexdigest() + suffix)

    def get(self, url: str) -> str | None:
        path = self._path(url, ".html")
        if not path.exists() or self.now() - path.stat().st_mtime >= self.ttl_hours * 3600:
            return None
        return path.read_text(encoding="utf-8")

    def put(self, url: str, html: str) -> Path:
        return self.put_bytes(url, html.encode("utf-8"), ".html")

    def put_bytes(self, url: str, data: bytes, suffix: str) -> Path:
        path = self._path(url, suffix)
        self.root.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.utime(path, (self.now(), self.now()))
        return path

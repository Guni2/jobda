from hashlib import sha1

from jobda.parse.ocr.base import OCRResult


class FakeOCR:
    name = "fake"

    def __init__(self, texts: dict[str, str] | None = None):
        self.texts = texts or {}

    def extract(self, image: bytes) -> OCRResult:
        text = self.texts.get(sha1(image).hexdigest(), "")
        return OCRResult(text, 1.0 if text else 0.0)

from typing import Any

from jobda.parse.ocr.base import OCRResult


class EasyOCREngine:
    name = "easyocr"

    def __init__(self) -> None:
        from easyocr import Reader

        self._reader: Any = Reader(["ko", "en"], gpu=False)

    def extract(self, image: bytes) -> OCRResult:
        rows = self._reader.readtext(image)
        texts = [str(row[1]) for row in rows]
        scores = [float(row[2]) for row in rows]
        return OCRResult("\n".join(texts), sum(scores) / len(scores) if scores else 0.0)
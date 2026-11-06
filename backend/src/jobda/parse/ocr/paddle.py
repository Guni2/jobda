from io import BytesIO
from typing import Any

from jobda.parse.ocr.base import OCRResult


class PaddleOCREngine:
    name = "paddle"

    def __init__(self, lang: str = "korean"):
        from paddleocr import PaddleOCR

        self._engine: Any = PaddleOCR(lang=lang, enable_mkldnn=False)

    def extract(self, image: bytes) -> OCRResult:
        import numpy as np
        from PIL import Image

        pixels = np.asarray(Image.open(BytesIO(image)).convert("RGB"))[:, :, ::-1]
        texts: list[str] = []
        scores: list[float] = []
        for result in self._engine.predict(pixels):
            texts.extend(result["rec_texts"])
            scores.extend(float(score) for score in result["rec_scores"])
        return OCRResult("\n".join(texts), sum(scores) / len(scores) if scores else 0.0)


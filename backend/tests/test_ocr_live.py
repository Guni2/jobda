from io import BytesIO
from pathlib import Path

import pytest

from jobda.config import get_settings
from jobda.parse.ocr.easyocr import EasyOCREngine
from jobda.parse.ocr.paddle import PaddleOCREngine


@pytest.mark.live
def test_selected_ocr_korean():
    from PIL import Image, ImageDraw, ImageFont

    font_path = next(Path("/usr/share/fonts/opentype/noto").glob("NotoSansCJK-Regular.ttc"))
    image = Image.new("RGB", (700, 160), "white")
    ImageDraw.Draw(image).text(
        (30, 30), "백엔드 개발자", font=ImageFont.truetype(str(font_path), 56), fill="black"
    )
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    engine = get_settings().ocr_engine
    assert engine in ("paddle", "easyocr"), "Set OCR_ENGINE for the live test"
    ocr = EasyOCREngine() if engine == "easyocr" else PaddleOCREngine()
    result = ocr.extract(buffer.getvalue())
    assert "백엔드" in result.text

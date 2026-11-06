from dataclasses import dataclass
from typing import Protocol


@dataclass
class OCRResult:
    text: str
    confidence: float


class OCREngine(Protocol):
    name: str

    def extract(self, image: bytes) -> OCRResult: ...

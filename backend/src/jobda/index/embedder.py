from hashlib import sha256
from math import sqrt
from typing import Any, Protocol

from jobda.config import Settings


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class FakeEmbedder:
    name = "fake"

    def __init__(self, dim: int = 1024):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            vector = [0.0] * self.dim
            for token in text.split():
                vector[int(sha256(token.encode()).hexdigest(), 16) % self.dim] += 1
            norm = sqrt(sum(x * x for x in vector))
            if not norm:
                vector[0], norm = 1.0, 1.0
            vectors.append([x / norm for x in vector])
        return vectors


class BgeM3Embedder:
    name = "bge-m3"
    dim = 1024

    def __init__(self, batch_size: int = 16):
        from sentence_transformers import SentenceTransformer

        self.model: Any = SentenceTransformer("BAAI/bge-m3")
        self.batch_size = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = self.model.encode(
            texts, batch_size=self.batch_size, normalize_embeddings=True
        ).tolist()
        return vectors


def make_embedder(settings: Settings) -> Embedder:
    return FakeEmbedder() if settings.embedder == "fake" else BgeM3Embedder()

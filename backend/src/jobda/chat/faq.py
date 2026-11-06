from pathlib import Path

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from jobda.db.models import FaqItem
from jobda.index.embedder import Embedder


def load_faq(db: Session, path: Path, embedder: Embedder) -> int:
    rows = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    vectors = embedder.embed([r["question"] for r in rows])
    for row, vector in zip(rows, vectors, strict=True):
        item = db.scalar(select(FaqItem).where(FaqItem.question == row["question"]))
        if item is None:
            item = FaqItem(question=row["question"])
            db.add(item)
        item.answer, item.tags, item.embedding = row["answer"], row["tags"], vector
    db.flush()
    return len(rows)


def search_faq(db: Session, embedder: Embedder, question: str, min_score: float = 0.6) -> FaqItem | None:
    distance = FaqItem.embedding.cosine_distance(embedder.embed([question])[0])
    row = db.execute(select(FaqItem, distance).order_by(distance).limit(1)).first()
    return row[0] if row is not None and 1 - float(row[1]) >= min_score else None

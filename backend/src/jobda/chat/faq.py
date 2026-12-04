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


def search_faq(
    db: Session, embedder: Embedder, question: str, min_score: float = 0.6, min_margin: float = 0.05
) -> FaqItem | None:
    """Best FAQ item, only when it is close enough and clearly ahead of the runner-up.

    bge-m3 scores short Korean questions that share words like '공고' around 0.7 even when
    unrelated, so a near-tie means the question is not really covered by any item.
    """
    distance = FaqItem.embedding.cosine_distance(embedder.embed([question])[0])
    rows = db.execute(select(FaqItem, distance).order_by(distance).limit(2)).all()
    if not rows:
        return None
    best = 1 - float(rows[0][1])
    runner_up = 1 - float(rows[1][1]) if len(rows) > 1 else 0.0
    return rows[0][0] if best >= min_score and best - runner_up >= min_margin else None

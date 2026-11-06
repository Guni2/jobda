from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from jobda.config import get_settings


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


SessionLocal = sessionmaker(bind=make_engine(get_settings().database_url))


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session

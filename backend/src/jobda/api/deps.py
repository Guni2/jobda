import secrets
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from jobda.chat.budget import BudgetGuard
from jobda.chat.router import make_router
from jobda.chat.service import ChatService
from jobda.config import get_settings
from jobda.db.session import SessionLocal
from jobda.index.embedder import make_embedder
from jobda.llm.openai_client import make_llm
from jobda.refine.regions import RegionNormalizer


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise


def get_chat_service(db: Annotated[Session, Depends(get_db)]) -> ChatService:
    s = get_settings()
    llm = make_llm(s)
    return ChatService(
        db,
        make_router(s, llm),
        llm,
        make_embedder(s),
        RegionNormalizer.from_csv(s.data_dir / "ref/regions.csv", s.data_dir / "ref/region_aliases.csv"),
        BudgetGuard(db, s.daily_llm_budget_usd),
    )


def require_admin(x_admin_token: Annotated[str | None, Header()] = None) -> None:
    # Local only: replace this single dependency with Access JWT validation before deployment.
    if not x_admin_token or not secrets.compare_digest(x_admin_token, get_settings().admin_token):
        raise HTTPException(status_code=401, detail="관리자 인증이 필요합니다.")

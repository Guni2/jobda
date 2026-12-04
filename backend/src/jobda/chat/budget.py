from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobda.db.models import ChatLog


class BudgetGuard:
    def __init__(self, db: Session, limit_usd: float):
        self.db, self.limit_usd = db, limit_usd

    def spent_today(self) -> float:
        start = datetime.combine(datetime.now(ZoneInfo("Asia/Seoul")).date(), time(), ZoneInfo("Asia/Seoul"))
        end = start + timedelta(days=1)
        chat = self.db.scalar(
            select(func.coalesce(func.sum(ChatLog.cost_usd), 0)).where(
                ChatLog.created_at >= start, ChatLog.created_at < end
            )
        )
        return float(chat or 0)

    def allow(self) -> bool:
        return self.spent_today() < self.limit_usd

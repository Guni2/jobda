from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from jobda.db.models import ChatLog, PipelineRun, PipelineStepRun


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
        pipeline = self.db.scalar(
            select(func.coalesce(func.sum(PipelineStepRun.cost_usd), 0))
            .join(PipelineRun, PipelineRun.id == PipelineStepRun.run_id)
            .where(PipelineRun.started_at >= start, PipelineRun.started_at < end)
        )
        return float(chat or 0) + float(pipeline or 0)

    def allow(self) -> bool:
        return self.spent_today() < self.limit_usd

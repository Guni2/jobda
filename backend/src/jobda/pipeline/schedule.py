"""Run the pipeline at fixed local times on the scheduler host."""
import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

logger = logging.getLogger(__name__)
KST = ZoneInfo("Asia/Seoul")


def next_run_at(now: datetime, at: str) -> datetime:
    """Next occurrence of ``at`` (HH:MM) strictly after ``now``, in ``now``'s timezone."""
    hour, minute = (int(part) for part in at.split(":"))
    if not (0 <= hour < 24 and 0 <= minute < 60):
        raise ValueError(f"invalid time: {at}")
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    return candidate if candidate > now else candidate + timedelta(days=1)


def run_daily(
    job: Callable[[], None],
    at: str,
    *,
    now: Callable[[], datetime] = lambda: datetime.now(KST),
    sleep: Callable[[float], None] = time.sleep,
    iterations: int | None = None,
) -> None:
    """Sleep until ``at`` each day and run ``job``; a failed run is logged and the loop continues."""
    times = [value.strip() for value in at.split(",")]
    done = 0
    while iterations is None or done < iterations:
        current = now()
        target = min(next_run_at(current, value) for value in times)
        logger.info("next scheduled run at %s", target.isoformat())
        sleep(max(0.0, (target - now()).total_seconds()))
        try:
            job()
        except BaseException as exc:  # noqa: BLE001 - typer.Exit and errors must not stop the loop
            if isinstance(exc, KeyboardInterrupt):
                raise
            logger.warning("scheduled run failed: %s", type(exc).__name__)
        done += 1

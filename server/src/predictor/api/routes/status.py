from fastapi import APIRouter

from predictor.api.deps import AppSettings, DbSession, Now
from predictor.api.schemas.status import Status
from predictor.season import latest_sync, resolve_status

router = APIRouter()


@router.get("/status")
def read_status(db: DbSession, settings: AppSettings, now: Now) -> Status:
    info = resolve_status(db, now, settings.min_season)
    sync = latest_sync(db)
    return Status(
        phase=info.phase,
        season=info.season,
        standings_season=info.standings_season,
        latest_completed_round=info.latest_completed_round,
        next_event=info.next_event,
        last_sync_at=sync.finished_at if sync else None,
        last_sync_status=sync.status if sync else None,
    )

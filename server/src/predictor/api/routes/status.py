from typing import Annotated

from fastapi import APIRouter, Depends, Request

from predictor.api.deps import AppSettings, DbSession, Now
from predictor.api.schemas.status import ModelInfo, Status
from predictor.inference.store import LoadedModel
from predictor.season import latest_sync, resolve_status

router = APIRouter()


def get_current_model(request: Request) -> LoadedModel | None:
    return request.app.state.model_store.current()


CurrentModel = Annotated[LoadedModel | None, Depends(get_current_model)]


def model_info(model: LoadedModel) -> ModelInfo:
    manifest = model.manifest
    return ModelInfo(
        tag=model.tag,
        created_at=manifest.created_at,
        data_cutoff_season=manifest.data_cutoff.season,
        data_cutoff_round=manifest.data_cutoff.round,
        objective=manifest.objective,
    )


@router.get("/status")
def read_status(db: DbSession, settings: AppSettings, now: Now, model: CurrentModel) -> Status:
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
        model=model_info(model) if model else None,
    )

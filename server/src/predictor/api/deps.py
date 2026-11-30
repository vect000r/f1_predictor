from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Path, Query, Request
from sqlalchemy.orm import Session

from predictor.db.models import Season
from predictor.settings import Settings


def get_db(request: Request) -> Iterator[Session]:
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_now() -> datetime:
    return datetime.now(UTC)


YEAR_MIN = 1950
YEAR_MAX = 2100
ROUND_MIN = 1
ROUND_MAX = 99

YearPath = Annotated[int, Path(ge=YEAR_MIN, le=YEAR_MAX)]
RoundPath = Annotated[int, Path(ge=ROUND_MIN, le=ROUND_MAX)]
YearQuery = Annotated[int, Query(ge=YEAR_MIN, le=YEAR_MAX)]
RoundQuery = Annotated[int, Query(ge=ROUND_MIN, le=ROUND_MAX)]

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
Now = Annotated[datetime, Depends(get_now)]


def season_year(year: YearPath, db: DbSession, settings: AppSettings) -> int:
    if year < settings.min_season or db.get(Season, year) is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return year

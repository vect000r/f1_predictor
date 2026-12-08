import logging
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from predictor.domain import SessionKind
from predictor.ingest.common import IngestResult
from predictor.ingest.results import SessionRow, find_race_session, replace_session_rows
from predictor.sources.jolpica import JolpicaQualifying

logger = logging.getLogger(__name__)

NO_POSITION_TEXT = "N"


def qualifying_values(row: JolpicaQualifying) -> dict[str, Any]:
    position_text = NO_POSITION_TEXT if row.position is None else str(row.position)
    return {
        "car_number": row.car_number,
        "position": row.position,
        "position_text": position_text,
        "grid": None,
        "points": 0,
        "status": None,
        "laps": None,
        "q1": row.q1,
        "q2": row.q2,
        "q3": row.q3,
    }


def upsert_qualifying(
    db: Session,
    rows: Sequence[JolpicaQualifying],
    min_season: int,
    now: datetime | None = None,
) -> IngestResult:
    stamp = now or datetime.now(UTC)
    groups: dict[tuple[int, int], list[JolpicaQualifying]] = defaultdict(list)
    for row in rows:
        if row.season >= min_season:
            groups[(row.season, row.round)].append(row)
    result = IngestResult()
    for (season, round_number), group in groups.items():
        race_session = find_race_session(db, season, round_number, SessionKind.QUALIFYING)
        if race_session is None:
            logger.warning(
                "skipping qualifying for season %s round %s: session not stored",
                season,
                round_number,
            )
            continue
        entries = [SessionRow(row.driver, row.constructor, qualifying_values(row)) for row in group]
        result += replace_session_rows(db, race_session, entries, stamp)
    return result

from collections.abc import Sequence
from datetime import date, timedelta

from sqlalchemy import Connection

from predictor.domain import SessionKind
from predictor.ml import store
from predictor.ml.dump_load import lap_stats, parse_duration_ms
from predictor.sources.jolpica import (
    JolpicaClient,
    JolpicaConstructor,
    JolpicaDriver,
    JolpicaLapTiming,
    JolpicaPitStop,
    JolpicaQualifying,
    JolpicaRace,
    JolpicaResult,
)

TOPUP_WINDOW = timedelta(days=14)
DID_NOT_START = "did not start"
DISQUALIFIED = "disqualified"
FINISHED = "finished"
LAPPED = "lapped"
POSITION_TEXT_CLASSES = {"D": store.DSQ, "E": store.DSQ, "W": store.DNS, "F": store.DNQ}


def classify_result(position_text: str, status: str | None) -> str:
    text = (status or "").lower()
    if text == DISQUALIFIED:
        return store.DSQ
    if text == DID_NOT_START:
        return store.DNS
    if position_text in POSITION_TEXT_CLASSES:
        return POSITION_TEXT_CLASSES[position_text]
    if position_text.isdigit():
        if text == FINISHED:
            return store.FINISHED
        if text == LAPPED or text.startswith("+"):
            return store.LAPPED
    return store.DNF


def topup_start(today: date, dump_date: date) -> date:
    return min(today - TOPUP_WINDOW, dump_date)


def races_in_window(client: JolpicaClient, start: date, today: date) -> list[JolpicaRace]:
    return [
        race
        for season in range(start.year, today.year + 1)
        for race in client.schedule(season)
        if start <= race.date <= today
    ]


def result_row(session: str, result: JolpicaResult) -> dict:
    return {
        "season": result.season,
        "round": result.round,
        "session": session,
        "driver_id": result.driver.id,
        "constructor_id": result.constructor.id,
        "car_number": result.car_number,
        "grid": result.grid,
        "position": result.position,
        "status_class": classify_result(result.position_text, result.status),
        "laps": result.laps,
        "points": result.points,
        "q_best_ms": None,
    }


def qualifying_row(result: JolpicaQualifying) -> dict:
    times = [parse_duration_ms(text) for text in (result.q1, result.q2, result.q3)]
    return {
        "season": result.season,
        "round": result.round,
        "session": store.SESSION_QUALIFYING,
        "driver_id": result.driver.id,
        "constructor_id": result.constructor.id,
        "car_number": result.car_number,
        "grid": None,
        "position": result.position,
        "status_class": store.FINISHED,
        "laps": None,
        "points": None,
        "q_best_ms": min((time for time in times if time is not None), default=None),
    }


def pit_rows(race: JolpicaRace, stops: Sequence[JolpicaPitStop]) -> list[dict]:
    totals: dict[str, list[int]] = {}
    for stop in stops:
        duration = parse_duration_ms(stop.duration)
        if duration is not None:
            totals.setdefault(stop.driver_id, []).append(duration)
    return [
        {
            "season": race.season,
            "round": race.round,
            "driver_id": driver_id,
            "stops": len(durations),
            "total_ms": sum(durations),
        }
        for driver_id, durations in totals.items()
    ]


def lap_rows(
    race: JolpicaRace,
    timings: Sequence[JolpicaLapTiming],
    stops: Sequence[JolpicaPitStop],
) -> list[dict]:
    pit_in = {(stop.driver_id, stop.lap) for stop in stops}
    laps: dict[str, list[tuple[int, int, bool]]] = {}
    for timing in timings:
        time_ms = parse_duration_ms(timing.time)
        if time_ms is not None:
            is_pit_in = (timing.driver_id, timing.lap) in pit_in
            laps.setdefault(timing.driver_id, []).append((timing.lap, time_ms, is_pit_in))
    return [
        {
            "season": race.season,
            "round": race.round,
            "driver_id": driver_id,
            **vars(lap_stats(rows)),
        }
        for driver_id, rows in laps.items()
    ]


def driver_row(driver: JolpicaDriver) -> dict:
    born = date.fromisoformat(driver.date_of_birth) if driver.date_of_birth else None
    return {
        "id": driver.id,
        "code": driver.code,
        "given_name": driver.given_name,
        "family_name": driver.family_name,
        "date_of_birth": born,
    }


def constructor_row(constructor: JolpicaConstructor) -> dict:
    return {"id": constructor.id, "name": constructor.name}


def topup_race(client: JolpicaClient, connection: Connection, race: JolpicaRace) -> bool:
    has_sprint = any(session.kind == SessionKind.SPRINT for session in race.sessions)
    qualifying = client.qualifying(race.season, race.round)
    sprint = client.sprint_results(race.season, race.round) if has_sprint else []
    results = client.race_results(race.season, race.round)
    classified = [*qualifying, *sprint, *results]
    if not classified:
        return False
    stops = client.pit_stops(race.season, race.round) if results else []
    timings = client.laps(race.season, race.round) if results else []
    store.insert_missing(connection, store.drivers, [driver_row(row.driver) for row in classified])
    store.insert_missing(
        connection, store.constructors, [constructor_row(row.constructor) for row in classified]
    )
    race_row = {
        "season": race.season,
        "round": race.round,
        "date": race.date,
        "name": race.name,
        "circuit_id": race.circuit.id,
        "has_sprint": has_sprint,
    }
    store.replace_race_rows(connection, store.races, race.season, race.round, [race_row])
    for session, rows in (
        (store.SESSION_QUALIFYING, [qualifying_row(row) for row in qualifying]),
        (store.SESSION_SPRINT, [result_row(store.SESSION_SPRINT, row) for row in sprint]),
        (store.SESSION_RACE, [result_row(store.SESSION_RACE, row) for row in results]),
    ):
        store.replace_race_rows(
            connection, store.entries, race.season, race.round, rows, session=session
        )
    store.replace_race_rows(
        connection, store.pit_stats, race.season, race.round, pit_rows(race, stops)
    )
    store.replace_race_rows(
        connection, store.lap_stats, race.season, race.round, lap_rows(race, timings, stops)
    )
    return True


def top_up(
    client: JolpicaClient, connection: Connection, dump_date: date, today: date
) -> date | None:
    latest = None
    for race in races_in_window(client, topup_start(today, dump_date), today):
        if topup_race(client, connection, race):
            latest = max(latest or race.date, race.date)
    return latest

from datetime import date, timedelta

from predictor.model.features import FEATURE_NAMES, FeatureParams, build_matrix
from predictor.model.records import Entry, History, RaceInfo

PARAMS = FeatureParams(era_start_years=[2030, 2033], form_half_life_races=1)


def race(season, round_number, circuit="ring"):
    day = date(season, 1, 1) + timedelta(weeks=round_number)
    return RaceInfo(season, round_number, day, circuit, has_sprint=False)


def result(info, driver, team="red", position=1, **values):
    values = {"grid": position, "points": 0.0, "status_class": "finished"} | values
    return Entry(info.season, info.round, "race", driver, team, position=position, **values)


def quali(info, driver, team="red", position=1, time=90_000):
    return Entry(
        info.season, info.round, "qualifying", driver, team, position=position, q_best_ms=time
    )


def sprint(info, driver, team="red", position=1, points=0.0):
    return Entry(info.season, info.round, "sprint", driver, team, position=position, points=points)


def history(*weekends):
    races = [info for info, _ in weekends]
    return History.of(races, [entry for _, entries in weekends for entry in entries])


def features(past, target, mode="race_pre", entries=(), params=PARAMS):
    full = History.of([*past.races, target], [*past.entries, *entries])
    matrix = build_matrix(full, target, mode, params)
    return {
        driver: dict(zip(FEATURE_NAMES[mode], row.tolist(), strict=True))
        for driver, row in zip(matrix.driver_ids, matrix.X, strict=True)
    }

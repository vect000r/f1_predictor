from enum import StrEnum


class SessionKind(StrEnum):
    QUALIFYING = "qualifying"
    SPRINT_QUALIFYING = "sprint_qualifying"
    SPRINT = "sprint"
    RACE = "race"


RESULT_SESSION_KINDS = (SessionKind.QUALIFYING, SessionKind.SPRINT, SessionKind.RACE)


class DataSource(StrEnum):
    JOLPICA = "jolpica"
    OPENF1 = "openf1"

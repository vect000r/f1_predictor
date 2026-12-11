from collections.abc import Sequence

BEFORE_FIRST_ERA = 0


def era_of(season: int, era_start_years: Sequence[int]) -> int:
    return max((year for year in era_start_years if year <= season), default=BEFORE_FIRST_ERA)

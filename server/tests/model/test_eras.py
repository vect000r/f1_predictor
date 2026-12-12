import pytest

from predictor.model.eras import era_of


@pytest.mark.parametrize(
    ("season", "expected"),
    [(2029, 0), (2030, 2030), (2032, 2030), (2033, 2033), (2050, 2033)],
)
def test_era_of_a_season(season, expected):
    assert era_of(season, [2033, 2030]) == expected

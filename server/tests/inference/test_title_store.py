import pytest

from predictor.inference.title_store import TitleStore
from predictor.model.championship_sim import ChampionshipForecast, Outlook

TAG = "model-2034-01-01-1"
FORECAST = ChampionshipForecast(
    {"ada": Outlook(0.75, 1.0, 120.5, 90.0, 150.0)},
    {"team0": Outlook(0.5, 0.9, 200.0, 170.0, 230.0)},
)


def counting(calls):
    def compute():
        calls.append(1)
        return FORECAST

    return compute


def test_a_stored_forecast_survives_a_new_store(tmp_path):
    calls = []
    TitleStore(tmp_path / "odds").get_or_compute(TAG, ("a",), counting(calls))

    reloaded = TitleStore(tmp_path / "odds").get_or_compute(TAG, ("a",), counting(calls))

    assert (reloaded, len(calls)) == (FORECAST, 1)


def test_different_inputs_are_computed_separately(tmp_path):
    store, calls = TitleStore(tmp_path / "odds"), []

    store.get_or_compute(TAG, ("a",), counting(calls))
    store.get_or_compute(TAG, ("b",), counting(calls))

    assert len(calls) == 2


@pytest.mark.parametrize("content", ["", "not json", "[]", '{"drivers": []}', '{"drivers": {}}'])
def test_a_damaged_file_is_computed_again_and_repaired(tmp_path, content):
    store, calls = TitleStore(tmp_path / "odds"), []
    store.get_or_compute(TAG, ("a",), counting(calls))
    next((tmp_path / "odds" / TAG).iterdir()).write_text(content)

    assert store.get_or_compute(TAG, ("a",), counting(calls)) == FORECAST
    assert store.get_or_compute(TAG, ("a",), counting(calls)) == FORECAST
    assert len(calls) == 2


def test_an_unwritable_directory_still_returns_the_forecast(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("")

    assert TitleStore(blocker / "odds").get_or_compute(TAG, ("a",), counting([])) == FORECAST

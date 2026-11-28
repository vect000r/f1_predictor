from pathlib import Path

from predictor.main import create_app
from predictor.settings import get_settings

SERVER_ROOT = Path(__file__).resolve().parents[1]


def test_populates_cache_without_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL")

    assert get_settings().database_url.endswith("var/app.db")


def test_create_app_uses_isolated_database(tmp_path):
    app = create_app()

    assert app.state.settings.database_url.startswith(f"sqlite:///{tmp_path}")
    assert not (SERVER_ROOT / "var" / "app.db").exists()


def test_session_factory_is_bound_to_the_app_engine():
    app = create_app()

    assert app.state.session_factory.kw["bind"] is app.state.engine

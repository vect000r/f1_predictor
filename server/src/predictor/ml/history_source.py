from pathlib import Path

from sqlalchemy import create_engine

from predictor.model.history_db import read_history
from predictor.model.records import History


def load_history(path: Path) -> History:
    if not path.is_file():
        raise FileNotFoundError(path)
    engine = create_engine(f"sqlite:///{path}")
    try:
        return read_history(engine)
    finally:
        engine.dispose()

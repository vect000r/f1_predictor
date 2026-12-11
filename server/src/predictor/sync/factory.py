from datetime import timedelta

from predictor.db.engine import create_db_engine, make_session_factory
from predictor.settings import Settings
from predictor.sources.jolpica import create_jolpica_client
from predictor.sources.openf1 import create_openf1_client
from predictor.sync.policy import SyncPolicy
from predictor.sync.runner import SyncRunner


class ManagedSyncRunner(SyncRunner):
    def __init__(self, settings: Settings) -> None:
        self._engine = create_db_engine(settings.database_url)
        super().__init__(
            make_session_factory(self._engine),
            create_jolpica_client(settings),
            create_openf1_client(settings),
            settings,
            policy=SyncPolicy(model_refresh_interval=timedelta(hours=settings.model_refresh_hours)),
        )

    def close(self) -> None:
        self._jolpica.close()
        self._openf1.close()
        self._engine.dispose()


def create_sync_runner(settings: Settings) -> ManagedSyncRunner:
    return ManagedSyncRunner(settings)

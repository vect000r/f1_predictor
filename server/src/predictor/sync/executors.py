from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from predictor.ingest.common import IngestResult
from predictor.settings import Settings
from predictor.sources.jolpica import JolpicaClient
from predictor.sources.openf1 import OpenF1Client
from predictor.sync.plan import SyncTask, TaskKind


@dataclass(frozen=True)
class ExecutionContext:
    session: Session
    jolpica: JolpicaClient
    openf1: OpenF1Client
    settings: Settings
    now: datetime


Executor = Callable[[ExecutionContext, SyncTask], IngestResult]

EXECUTORS: Mapping[TaskKind, Executor] = {}

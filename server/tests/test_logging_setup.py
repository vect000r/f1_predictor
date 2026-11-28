import logging

import pytest

from predictor.logging_setup import LOG_FORMAT, configure_logging
from predictor.main import create_app
from predictor.settings import Settings


@pytest.fixture
def root_logger():
    root = logging.getLogger()
    saved_handlers = list(root.handlers)
    saved_level = root.level
    yield root
    root.handlers = saved_handlers
    root.setLevel(saved_level)


def test_create_app_keeps_log_capture_working(caplog):
    create_app(Settings(_env_file=None))

    logging.getLogger("predictor.test").warning("probe-message")

    assert "probe-message" in caplog.text


def test_existing_handlers_are_kept(root_logger):
    sentinel = logging.NullHandler()
    root_logger.handlers = [sentinel]

    configure_logging("INFO")

    assert root_logger.handlers == [sentinel]


def test_level_is_set_even_when_handlers_exist(root_logger):
    root_logger.handlers = [logging.NullHandler()]

    configure_logging("ERROR")

    assert root_logger.level == logging.ERROR


def test_empty_root_gets_one_stream_handler(root_logger):
    root_logger.handlers = []

    configure_logging("DEBUG")

    assert len(root_logger.handlers) == 1
    handler = root_logger.handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    assert handler.formatter._fmt == LOG_FORMAT
    assert root_logger.level == logging.DEBUG


def test_second_call_adds_no_handler(root_logger):
    root_logger.handlers = []

    configure_logging("DEBUG")
    configure_logging("INFO")

    assert len(root_logger.handlers) == 1
    assert root_logger.level == logging.INFO

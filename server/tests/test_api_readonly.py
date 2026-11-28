import re

import pytest

READ_OPERATIONS = {"get", "head"}
HTTP_OPERATIONS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
WRITE_METHODS = ["POST", "PUT", "PATCH", "DELETE"]
REJECTED_STATUS_CODES = {404, 405, 422}
DUMMY_PATH_VALUE = "1"


def schema_paths(client):
    return client.app.openapi()["paths"]


def fill_path_parameters(path):
    return re.sub(r"\{[^}]+\}", DUMMY_PATH_VALUE, path)


def test_the_schema_is_not_empty_and_lists_the_health_check(client):
    paths = schema_paths(client)

    assert paths
    assert "/healthz" in paths


def test_every_schema_path_offers_only_read_operations(client):
    for path, operations in schema_paths(client).items():
        assert set(operations) & HTTP_OPERATIONS <= READ_OPERATIONS, path


@pytest.mark.parametrize("method", WRITE_METHODS)
def test_write_methods_are_rejected_on_every_schema_path(client, method):
    paths = schema_paths(client)

    assert paths
    for path in paths:
        response = client.request(method, fill_path_parameters(path))
        assert response.status_code in REJECTED_STATUS_CODES, f"{method} {path}"

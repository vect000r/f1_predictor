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


def test_the_schema_lists_the_health_check_and_only_read_operations(client):
    paths = schema_paths(client)

    assert "/healthz" in paths
    for path, operations in paths.items():
        assert set(operations) & HTTP_OPERATIONS <= READ_OPERATIONS, path


def test_the_schema_lists_the_status_and_seasons_api_paths(client):
    api_paths = [path for path in schema_paths(client) if path.startswith("/api/")]

    assert api_paths
    assert {"/api/status", "/api/seasons"} <= set(api_paths)


@pytest.mark.parametrize("method", WRITE_METHODS)
def test_write_methods_are_rejected_on_every_schema_path(client, method):
    for path in schema_paths(client):
        response = client.request(method, fill_path_parameters(path))
        assert response.status_code in REJECTED_STATUS_CODES, f"{method} {path}"

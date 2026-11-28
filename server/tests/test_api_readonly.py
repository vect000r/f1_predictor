import pytest

WRITE_METHODS = ["POST", "PUT", "PATCH", "DELETE"]
API_PREFIXES = [
    "/api/status",
    "/api/seasons",
    "/api/seasons/2031/schedule",
    "/api/seasons/2031/standings/drivers",
    "/api/seasons/2031/drivers",
    "/api/predictions/race",
]


def iter_routes(routes):
    for route in routes:
        included = getattr(route, "original_router", None)
        if included is not None:
            yield from iter_routes(included.routes)
        elif hasattr(route, "methods"):
            yield route


def test_every_route_allows_only_read_methods(client):
    routes = list(iter_routes(client.app.routes))

    assert routes
    for route in routes:
        assert set(route.methods) <= {"GET", "HEAD"}, route.path


@pytest.mark.parametrize("path", API_PREFIXES)
@pytest.mark.parametrize("method", WRITE_METHODS)
def test_write_methods_never_succeed(client, method, path):
    response = client.request(method, path)

    assert not 200 <= response.status_code < 300

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "predictor"


def module_parts(path):
    return ("predictor", *path.relative_to(PACKAGE).with_suffix("").parts)


def imported_names(source, parts):
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = list(parts[: -node.level]) if node.level else []
            module = ".".join([*base, *([node.module] if node.module else [])])
            yield module
            yield from (f"{module}.{alias.name}" for alias in node.names)


def violations(paths, forbidden):
    return [
        f"{path.relative_to(PACKAGE)}: {name}"
        for path in paths
        for name in imported_names(path.read_text(), module_parts(path))
        if any(name == root or name.startswith(f"{root}.") for root in forbidden)
    ]


def test_runtime_modules_do_not_import_training_code():
    paths = [path for path in PACKAGE.rglob("*.py") if path.relative_to(PACKAGE).parts[0] != "ml"]

    assert violations(paths, ["predictor.ml"]) == []


def test_model_modules_import_neither_training_nor_api_code():
    paths = list((PACKAGE / "model").rglob("*.py"))

    assert violations(paths, ["predictor.ml", "predictor.api"]) == []


@pytest.mark.parametrize(
    "source",
    [
        "import predictor.ml.store",
        "from predictor import ml",
        "from predictor.ml.store import races",
        "from ..ml import store",
        "from .. import ml",
    ],
)
def test_forbidden_imports_are_detected(source):
    names = list(imported_names(source, ("predictor", "model", "features")))

    assert any(name == "predictor.ml" or name.startswith("predictor.ml.") for name in names)

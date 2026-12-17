import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).parent.parent
DATA = Path(__file__).parent / "data" / "schema"

VALID = sorted((DATA / "valid").glob("*.json"))
INVALID = sorted((DATA / "invalid").glob("*.json"))


def _load(path: Path):
    return json.loads(path.read_text())


@pytest.fixture(scope="module")
def validator() -> Draft202012Validator:
    schema = _load(ROOT / "api" / "schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def test_test_data_exists():
    assert VALID, "no files in valid/"
    assert INVALID, "no files in invalid/"


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.stem)
def test_valid_query_is_accepted(validator, path):
    errors = [e.message for e in validator.iter_errors(_load(path))]
    assert not errors


@pytest.mark.parametrize("path", INVALID, ids=lambda p: p.stem)
def test_invalid_query_is_rejected(validator, path):
    assert not validator.is_valid(_load(path))

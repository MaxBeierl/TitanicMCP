"""The published schema must accept and reject the same cases as api/schema.json."""

import pytest
from jsonschema import Draft202012Validator


@pytest.fixture
def published_validator(published_tool) -> Draft202012Validator:
    return Draft202012Validator(published_tool.input_schema)


@pytest.mark.anyio
async def test_published_schema_accepts_valid_case(published_validator, valid_case):
    assert published_validator.is_valid(valid_case)


@pytest.mark.anyio
async def test_published_schema_rejects_invalid_case(published_validator, invalid_case):
    assert not published_validator.is_valid(invalid_case)

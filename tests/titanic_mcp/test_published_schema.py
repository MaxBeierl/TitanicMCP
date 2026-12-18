"""The published input and output schemas must accept and reject the same cases as api/."""

import pytest
from jsonschema import Draft202012Validator


@pytest.fixture
def published_validators(published_tool) -> dict[str, Draft202012Validator]:
    return {
        "input": Draft202012Validator(published_tool.input_schema),
        "output": Draft202012Validator(published_tool.output_schema),
    }


@pytest.mark.anyio
async def test_published_schema_accepts_valid_case(published_validators, valid_case):
    schema, case = valid_case
    assert published_validators[schema].is_valid(case)


@pytest.mark.anyio
async def test_published_schema_rejects_invalid_case(published_validators, invalid_case):
    schema, case = invalid_case
    assert not published_validators[schema].is_valid(case)

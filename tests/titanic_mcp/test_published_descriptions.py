"""Agents pick and fill the tool by its descriptions. They must equal those in api/schema.json."""

import pytest


def descriptions(schema: dict) -> dict[str, str]:
    return {name: field["description"] for name, field in schema["properties"].items()}


@pytest.mark.anyio
async def test_published_fields_have_the_descriptions_of_api_schema(published_tool, api_schema):
    assert descriptions(published_tool.input_schema) == descriptions(api_schema)


@pytest.mark.anyio
async def test_published_tool_description_is_the_api_schema_description(published_tool, api_schema):
    assert published_tool.description == api_schema["description"]

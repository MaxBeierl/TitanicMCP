"""Agents pick and fill the tool by its descriptions. They must equal those in api/."""

import pytest


def descriptions(properties: dict) -> dict[str, str | None]:
    return {name: field.get("description") for name, field in properties.items()}


def published_row(published_tool) -> dict:
    return published_tool.output_schema["properties"]["rows"]["items"]


@pytest.mark.anyio
async def test_published_fields_have_the_descriptions_of_input_schema(published_tool, input_schema):
    assert descriptions(published_tool.input_schema["properties"]) == descriptions(
        input_schema["properties"]
    )


@pytest.mark.anyio
async def test_published_tool_description_is_the_input_schema_description(
    published_tool, input_schema
):
    assert published_tool.description == input_schema["description"]


@pytest.mark.anyio
async def test_published_result_has_the_descriptions_of_output_schema(
    published_tool, output_schema
):
    assert published_tool.output_schema["description"] == output_schema["description"]
    assert descriptions(published_tool.output_schema["properties"]) == descriptions(
        output_schema["properties"]
    )


@pytest.mark.anyio
async def test_published_row_columns_have_the_descriptions_of_output_schema(
    published_tool, output_schema
):
    assert descriptions(published_row(published_tool)["properties"]) == descriptions(
        output_schema["$defs"]["row"]["properties"]
    )

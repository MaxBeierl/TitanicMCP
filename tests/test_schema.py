import pytest
from jsonschema import Draft202012Validator


@pytest.fixture(scope="module")
def validators(input_schema, output_schema) -> dict[str, Draft202012Validator]:
    schemas = {"input": input_schema, "output": output_schema}
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    return {name: Draft202012Validator(schema) for name, schema in schemas.items()}


def row_columns(output_schema: dict) -> dict:
    return output_schema["$defs"]["row"]["properties"]


def test_valid_case_is_accepted(validators, valid_case):
    schema, case = valid_case
    errors = [e.message for e in validators[schema].iter_errors(case)]
    assert not errors


def test_invalid_case_is_rejected(validators, invalid_case):
    schema, case = invalid_case
    assert not validators[schema].is_valid(case)


def test_output_columns_are_the_metrics_and_dimensions_of_input(input_schema, output_schema):
    defs = input_schema["$defs"]
    assert set(row_columns(output_schema)) == {*defs["metric"]["enum"], *defs["dimension"]["enum"]}


def test_output_dimension_columns_have_the_values_of_input(input_schema, output_schema):
    defs = input_schema["$defs"]
    columns = row_columns(output_schema)
    assert {d: columns[d]["enum"] for d in defs["dimension"]["enum"]} == {
        d: defs[f"{d}_value"]["enum"] for d in defs["dimension"]["enum"]
    }

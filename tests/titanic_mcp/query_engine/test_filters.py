import pytest

from titanic_mcp.models import Condition, Filter


def _condition(dimension, operator, value) -> Condition:
    return Condition.model_validate({"dimension": dimension, "operator": operator, "value": value})


def test_every_condition_of_the_model_is_mapped_to_sql(filter_mapper, render, condition):
    assert render(filter_mapper.condition(condition))


@pytest.mark.parametrize(
    ("null_condition", "sql"),
    [
        (_condition("sex", "eq", None), "passengers.sex IS NULL"),
        (_condition("sex", "neq", None), "passengers.sex IS NOT NULL"),
        (_condition("sex", "neq", "male"), "passengers.sex != 'male'"),
        (_condition("sex", "in", [None, None]), "passengers.sex IS NULL"),
        (
            _condition("sex", "in", ["male", None, "male"]),
            "passengers.sex IN ('male') OR passengers.sex IS NULL",
        ),
    ],
    ids=["eq_null", "neq_null", "neq_value", "in_only_null", "in_with_null_and_duplicates"],
)
def test_unknown_values_are_matched_only_by_null(filter_mapper, render, null_condition, sql):
    assert render(filter_mapper.condition(null_condition)) == sql


def test_conditions_of_one_clause_are_joined_with_or(filter_mapper, render):
    clause = Filter([_condition("sex", "eq", "male"), _condition("pclass", "eq", "First")])
    (sql,) = map(render, filter_mapper.map([clause]))
    assert sql == "passengers.sex = 'male' OR passengers.pclass = 'First'"

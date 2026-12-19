import types
from typing import Any, Literal, Union, get_args, get_origin

import pytest
from pydantic import RootModel
from sqlalchemy import ClauseElement
from sqlalchemy.engine.default import DefaultDialect

from titanic_mcp.models import Condition, Dimension, Metric
from titanic_mcp.query_engine import (
    QueryEngine,
    create_default_query_engine,
)
from titanic_mcp.query_engine.dimensions import DimensionMapper
from titanic_mcp.query_engine.filters import FilterMapper
from titanic_mcp.query_engine.mapper import QueryMapper
from titanic_mcp.query_engine.metrics import MetricMapper


def _values(annotation: Any) -> list[Any]:
    """Gives every value that the model allows, and one sample for numbers.

    Fails for an unknown type, so that a new kind of value in the API cannot go untested.
    """
    if annotation is None or annotation is types.NoneType:
        return [None]
    if isinstance(annotation, type) and issubclass(annotation, RootModel):
        return _values(annotation.model_fields["root"].annotation)
    if get_origin(annotation) is Literal:
        return list(get_args(annotation))
    if get_origin(annotation) in (Union, types.UnionType):
        return [value for arg in get_args(annotation) for value in _values(arg)]
    if get_origin(annotation) is list:
        (item,) = get_args(annotation)
        items = _values(item)
        return [[value] for value in items] + [items]
    if annotation is float:
        return [18.5]
    raise TypeError(f"no test values for {annotation}")


def _conditions() -> list[Condition]:
    conditions = []
    for variant in get_args(Condition.model_fields["root"].annotation):
        fields = variant.model_fields
        (dimension,) = get_args(fields["dimension"].annotation)
        for operator in get_args(fields["operator"].annotation):
            for value in _values(fields["value"].annotation):
                conditions.append(
                    Condition(root=variant(dimension=dimension, operator=operator, value=value))
                )
    return conditions


def _condition_id(condition: Condition) -> str:
    variant = condition.root
    return f"{variant.dimension}-{variant.operator}-{variant.value}"


def pytest_generate_tests(metafunc):
    """Parametrizes metric, dimension and condition with every case of the generated models.

    An extension of the API thus extends the tests.
    """
    if "metric" in metafunc.fixturenames:
        metafunc.parametrize("metric", _values(Metric))
    if "dimension" in metafunc.fixturenames:
        metafunc.parametrize("dimension", _values(Dimension))
    if "condition" in metafunc.fixturenames:
        conditions = _conditions()
        metafunc.parametrize("condition", conditions, ids=map(_condition_id, conditions))


@pytest.fixture
def render():
    """Renders generic ANSI SQL with the values inline."""

    def render(clause: ClauseElement) -> str:
        return str(clause.compile(dialect=DefaultDialect(), compile_kwargs={"literal_binds": True}))

    return render


@pytest.fixture
def metric_mapper() -> MetricMapper:
    return MetricMapper()


@pytest.fixture
def dimension_mapper() -> DimensionMapper:
    return DimensionMapper()


@pytest.fixture
def filter_mapper(dimension_mapper) -> FilterMapper:
    return FilterMapper(dimension_mapper)


@pytest.fixture
def query_mapper(metric_mapper, dimension_mapper, filter_mapper) -> QueryMapper:
    return QueryMapper(metric_mapper, dimension_mapper, filter_mapper)


@pytest.fixture(scope="module")
def query_engine() -> QueryEngine:
    return create_default_query_engine()

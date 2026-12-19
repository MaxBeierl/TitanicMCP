import operator
from collections.abc import Callable
from typing import Any

from pydantic import RootModel
from sqlalchemy import ColumnElement, or_

from titanic_mcp.models import Condition, Filter
from titanic_mcp.query_engine.dimensions import DimensionMapper

Column = ColumnElement[Any]


def _membership(column: Column, values: list[Any]) -> ColumnElement[bool]:
    known = [value for value in dict.fromkeys(values) if value is not None]
    # IN never matches NULL, so null in the list needs its own condition
    parts = [column.in_(known)] if known else []
    return or_(*parts, column.is_(None)) if None in values else or_(*parts)


# A comparison with a known value never matches an unknown (null) value, as in SQL
OPERATORS: dict[str, Callable[[Column, Any], ColumnElement[bool]]] = {
    "eq": lambda column, value: column.is_(None) if value is None else column == value,
    "neq": lambda column, value: column.is_not(None) if value is None else column != value,
    "in": _membership,
    "lt": operator.lt,
    "lte": operator.le,
    "gt": operator.gt,
    "gte": operator.ge,
}


def _unwrap(value: Any) -> Any:
    if isinstance(value, list):
        return [_unwrap(item) for item in value]
    return value.root if isinstance(value, RootModel) else value


class FilterMapper:
    def __init__(self, dimensions: DimensionMapper):
        self._dimensions = dimensions

    def map(self, filters: list[Filter]) -> list[ColumnElement[bool]]:
        return [or_(*map(self.condition, clause.root)) for clause in filters]

    def condition(self, condition: Condition) -> ColumnElement[bool]:
        variant = condition.root
        column = self._dimensions.map(variant.dimension)
        return OPERATORS[variant.operator](column, _unwrap(variant.value))

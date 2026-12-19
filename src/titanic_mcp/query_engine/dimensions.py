from typing import Any

from sqlalchemy import ColumnElement

from titanic_mcp.query_engine.source import PASSENGERS

# age is not a group_by dimension, but filters accept it
NAMES = ("pclass", "sex", "embarked", "age_group", "age")


class DimensionMapper:
    def __init__(self):
        self._dimensions: dict[str, ColumnElement[Any]] = {
            name: PASSENGERS.c[name] for name in NAMES
        }

    def map(self, dimension: str) -> ColumnElement[Any]:
        return self._dimensions[dimension]

from typing import Any

from sqlalchemy import Select, select

from titanic_mcp.models import Query
from titanic_mcp.query_engine.dimensions import DimensionMapper
from titanic_mcp.query_engine.filters import FilterMapper
from titanic_mcp.query_engine.metrics import MetricMapper
from titanic_mcp.query_engine.source import PASSENGERS


class QueryMapper:
    def __init__(
        self,
        metrics: MetricMapper | None = None,
        dimensions: DimensionMapper | None = None,
        filters: FilterMapper | None = None,
    ):
        self._metrics = metrics or MetricMapper()
        self._dimensions = dimensions or DimensionMapper()
        self._filters = filters or FilterMapper(self._dimensions)

    def map(self, query: Query) -> Select[*tuple[Any, ...]]:
        group_bys = {d.root: self._dimensions.map(d.root) for d in query.group_bys}
        metrics = {m.root: self._metrics.map(m.root) for m in query.metrics}
        columns = group_bys | metrics
        return (
            select(*(column.label(name) for name, column in columns.items()))
            .select_from(PASSENGERS)
            .where(*self._filters.map(query.filters))
            .group_by(*group_bys.values())
        )

from typing import Any

from sqlalchemy import ColumnElement, Float, cast, func

from titanic_mcp.query_engine.source import PASSENGERS


class MetricMapper:
    def __init__(self):
        self._metrics: dict[str, ColumnElement[Any]] = {
            "passenger_count": func.count(),
            "survival_rate": func.avg(cast(PASSENGERS.c.survived, Float)),
            "average_fare": func.avg(PASSENGERS.c.fare),
        }

    def map(self, metric: str) -> ColumnElement[Any]:
        return self._metrics[metric]

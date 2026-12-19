from pathlib import Path

from sqlalchemy import Engine, create_engine

from titanic_mcp.models import Query, Row
from titanic_mcp.query_engine.mapper import QueryMapper

# Relative to this file, so it does not depend on the working directory
DATABASE = Path(__file__).parents[3] / "data" / "titanic.db"


class QueryEngine:
    """The handler of the query tool. Only the engine knows the backend."""

    def __init__(self, mapper: QueryMapper, engine: Engine):
        self._mapper = mapper
        self._engine = engine

    def __call__(self, query: Query) -> list[Row]:
        with self._engine.connect() as connection:
            result = connection.execute(self._mapper.map(query))
            return [Row.model_validate(row._mapping) for row in result]


def create_default_query_engine() -> QueryEngine:
    # The database then blocks writes itself, in addition to the validation (ADR 0006)
    engine = create_engine(f"sqlite:///file:{DATABASE}?mode=ro&uri=true")
    return QueryEngine(QueryMapper(), engine)

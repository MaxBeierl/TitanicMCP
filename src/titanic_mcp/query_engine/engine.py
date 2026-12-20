import logging
from pathlib import Path

from sqlalchemy import Engine, create_engine, literal, select
from sqlalchemy.exc import SQLAlchemyError

from titanic_mcp.models import Query, Row
from titanic_mcp.query_engine.mapper import QueryMapper
from titanic_mcp.query_engine.source import PASSENGERS
from titanic_mcp.tracing import traced_engine

logger = logging.getLogger(__name__)

# Relative to the working directory, which is the repository root for tests and local runs
DATABASE = Path("data/titanic.db")


class QueryEngine:
    """The handler of the query tool. Only the engine knows the backend."""

    def __init__(self, mapper: QueryMapper, engine: Engine):
        self._mapper = mapper
        self._engine = engine

    def __call__(self, query: Query) -> list[Row]:
        with self._engine.connect() as connection:
            result = connection.execute(self._mapper.map(query))
            return [Row.model_validate(row._mapping) for row in result]

    def is_healthy(self) -> bool:
        # Reads the source tables: "SELECT 1" alone would not open the SQLite file
        dummy_query = select(literal(1)).select_from(PASSENGERS).limit(1)

        try:
            with self._engine.connect() as connection:
                connection.execute(dummy_query)
        except SQLAlchemyError:
            logger.exception("Health check failed: the database is not available")
            return False
        return True


def create_default_query_engine(database: str | Path = DATABASE) -> QueryEngine:
    # The database then blocks writes itself, in addition to the validation (ADR 0006)
    engine = traced_engine(create_engine(f"sqlite:///file:{database}?mode=ro&uri=true"))
    return QueryEngine(QueryMapper(), engine)

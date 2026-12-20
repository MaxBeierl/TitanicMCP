import json
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from titanic_mcp.models import Query, QueryResult, Row
from titanic_mcp.query_engine import QueryEngine

# Counts from the database, see adhoc_analysis/titanic_overview.ipynb
PASSENGER_COUNT = 891
SURVIVORS = 342
UNKNOWN_AGE = 177
UNKNOWN_EMBARKED = 2

EXPECTED = Path(__file__).parents[2] / "data" / "expected_output"


def _rows(query_engine, **arguments) -> list[Row]:
    return query_engine(Query.model_validate(arguments))


def _comparable(rows: list[Row]) -> list[str]:
    """No row order is guaranteed, and the expected floats have 6 decimals."""
    return sorted(
        json.dumps(
            {
                k: round(v, 6) if isinstance(v, float) else v
                for k, v in row.model_dump(exclude_unset=True).items()
            },
            sort_keys=True,
        )
        for row in rows
    )


def test_every_valid_input_gives_its_expected_output(query_engine, valid_input_named):
    name, case = valid_input_named
    expected = QueryResult.model_validate_json((EXPECTED / f"{name}.json").read_text())
    assert _comparable(query_engine(Query.model_validate(case))) == _comparable(expected.rows)


def test_passenger_count_counts_all_passengers(query_engine):
    (row,) = _rows(query_engine, metrics=["passenger_count"])
    assert row.passenger_count == PASSENGER_COUNT


def test_survival_rate_is_the_share_of_survivors(query_engine):
    (row,) = _rows(query_engine, metrics=["survival_rate"])
    assert row.survival_rate == pytest.approx(SURVIVORS / PASSENGER_COUNT)


def test_groups_include_unknown_values(query_engine):
    rows = _rows(query_engine, metrics=["passenger_count"], group_bys=["embarked", "age_group"])
    assert sum(row.model_dump()["passenger_count"] for row in rows) == PASSENGER_COUNT


@pytest.mark.parametrize(
    ("filtered", "expected"), [("age", UNKNOWN_AGE), ("embarked", UNKNOWN_EMBARKED)]
)
def test_eq_null_matches_unknown_values(query_engine, filtered, expected):
    condition = {"dimension": filtered, "operator": "eq", "value": None}
    (row,) = _rows(query_engine, metrics=["passenger_count"], filters=[[condition]])
    assert row.passenger_count == expected


def test_age_group_is_unknown_exactly_when_age_is_unknown(query_engine):
    condition = {"dimension": "age_group", "operator": "eq", "value": None}
    (row,) = _rows(query_engine, metrics=["passenger_count"], filters=[[condition]])
    assert row.passenger_count == UNKNOWN_AGE


def test_metrics_without_matching_passengers_are_null(query_engine):
    condition = {"dimension": "age", "operator": "lt", "value": 0}
    (row,) = _rows(query_engine, metrics=["average_fare"], filters=[[condition]])
    assert row.average_fare is None


def test_rows_contain_only_the_requested_columns(query_engine):
    (row,) = _rows(query_engine, metrics=["average_fare"])
    assert row.model_dump(exclude_unset=True).keys() == {"average_fare"}


def test_database_of_the_default_query_engine_rejects_writes(query_engine):
    # access private property as workaround
    with query_engine._engine.connect() as connection, pytest.raises(OperationalError):
        connection.execute(text("CREATE TABLE intruder (id INTEGER)"))


def test_query_engine_with_available_database_is_healthy(query_engine):
    assert query_engine.is_healthy()


def test_query_engine_with_missing_database_is_unhealthy(query_mapper, tmp_path):
    engine = create_engine(f"sqlite:///file:{tmp_path / 'missing.db'}?mode=ro&uri=true")
    assert not QueryEngine(query_mapper, engine).is_healthy()

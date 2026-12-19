import re
from pathlib import Path

from titanic_mcp.models import Query

EXPECTED = Path(__file__).parents[2] / "data" / "sql_expressions"


def _normalize(sql: str) -> str:
    """Ignores line breaks, indentation and spaces around brackets and commas."""
    return re.sub(r"\s*([(),])\s*", r"\1", " ".join(sql.split()))


def test_every_valid_input_is_mapped_to_its_expected_sql(query_mapper, render, valid_input_named):
    name, case = valid_input_named
    expected = (EXPECTED / f"{name}.sql").read_text()
    assert _normalize(render(query_mapper.map(Query.model_validate(case)))) == _normalize(expected)

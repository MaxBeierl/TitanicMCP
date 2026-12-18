import pytest
from pydantic import ValidationError

from titanic_mcp.models import Query, QueryResult

MODELS = {"input": Query, "output": QueryResult}


def test_valid_case_is_accepted_by_model(valid_case):
    schema, case = valid_case
    MODELS[schema].model_validate(case)


def test_invalid_case_is_rejected_by_model(invalid_case):
    schema, case = invalid_case
    with pytest.raises(ValidationError):
        MODELS[schema].model_validate(case)

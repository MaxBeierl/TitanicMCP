import pytest
from pydantic import ValidationError

from titanic_mcp.models import Query


def test_valid_case_is_accepted_by_model(valid_case):
    Query.model_validate(valid_case)


def test_invalid_case_is_rejected_by_model(invalid_case):
    with pytest.raises(ValidationError):
        Query.model_validate(invalid_case)

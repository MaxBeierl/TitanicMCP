import json
from pathlib import Path

import pytest

DATA = Path(__file__).parent / "data"
API = Path(__file__).parents[1] / "api"
SCHEMAS = ("input", "output")


def _cases(schema: str, validity: str) -> list[tuple[str, dict]]:
    directory = DATA / f"{schema}_schema" / validity
    paths = sorted(directory.glob("*.json"))
    # Without this, an empty directory would silently skip its tests
    assert paths, f"no test data in {directory}"
    return [(path.stem, json.loads(path.read_text())) for path in paths]


def pytest_generate_tests(metafunc):
    """Parametrizes the shared test cases in tests/data.

    valid_input, invalid_input, valid_output and invalid_output give the cases of one schema.
    valid_case and invalid_case give (schema, case) for all schemas, for tests that are the same
    for input and output.
    The suffix _named, for example valid_input_named, gives (file name without suffix, case), for
    tests that compare a case with other test data of the same name.
    """
    for validity in ("valid", "invalid"):
        for schema in SCHEMAS:
            if (fixture := f"{validity}_{schema}") in metafunc.fixturenames:
                cases = _cases(schema, validity)
                metafunc.parametrize(fixture, [c for _, c in cases], ids=[s for s, _ in cases])
            if (fixture := f"{validity}_{schema}_named") in metafunc.fixturenames:
                cases = _cases(schema, validity)
                metafunc.parametrize(fixture, cases, ids=[s for s, _ in cases])
        if (fixture := f"{validity}_case") in metafunc.fixturenames:
            cases = [(f"{s}-{stem}", (s, c)) for s in SCHEMAS for stem, c in _cases(s, validity)]
            metafunc.parametrize(fixture, [c for _, c in cases], ids=[i for i, _ in cases])


@pytest.fixture(scope="session")
def input_schema() -> dict:
    return json.loads((API / "input_schema.json").read_text())


@pytest.fixture(scope="session")
def output_schema() -> dict:
    return json.loads((API / "output_schema.json").read_text())

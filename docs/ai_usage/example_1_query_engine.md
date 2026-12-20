# Example 1: Build the query engine

The text is verbatim. Intermediate progress messages and tool output are left out. `[…]` marks an omission.

### Me

> implement the query engine; put all files in a "query_engine" subfolder
> first, we need a mapper which maps the schema to a SQLAlchemy expression; for every valid input in the test data, create the model and put it into the mapper; then render ansi sql from it; add a test data folder with "sql_expressions", containing one for every valid input with the same name; compare those (if possible not verbatim)
> this mapper uses three helper classes that maps all metrics, dimensions and filter to SQLAlchemy expressions - those three classes need their tests that every possible type from the model is actually mapped (iterate over the model such that an api extension automatically extends the test)
> then this sql expression is fed into a connection that takes it backend (SQLite or x) only at initialization and is later backend agnostic; the connection is injected as a dependency via constructor; this returns the handler needed by the server

### Claude

[…]

**What was built and verified**:
- **`source.py`**: a `passengers` subquery holds all joins, turns the empty-string town into `NULL` and computes `age_group`. Keeping the `CASE` in a subquery means `GROUP BY` refers to a plain column. Otherwise its bound constants would appear twice, and strict ANSI databases such as PostgreSQL reject that.
- **The three mappers** `MetricMapper`, `DimensionMapper` and `FilterMapper` turn each metric, dimension and filter condition into a SQLAlchemy expression. **`QueryMapper`** combines them into one `SELECT` and ignores duplicates.
- **`Connection(engine)`**: only the engine knows the backend. **`QueryEngine(mapper, connection)`** is the server handler, and `__main__.py` uses it with a read-only SQLite engine.
- **Tests:**
  - The mapper tests read every metric, dimension, and condition variant × operator × value from the generated models: 3, 4 and 55 cases. If a new value type appears in the API without test values, a `TypeError` stops the tests.
  - There is one `tests/data/sql_expressions/<name>.sql` for each valid input. The comparison ignores layout, and the files use a stub `passengers` table so they show only the mapping.
  - Integration tests run against `data/titanic.db` and check known counts and that writes are rejected.

[…]

These choices still need your confirmation. They are open issues in `docs/architecture.md`, and I left them open there:
- **`age_group` thresholds:** child is under 18, adult is 18 to under 60, senior is 60 or older.
- **Unknown values:** an unknown value never matches a known value, so `sex neq "male"` leaves out passengers with unknown sex. Only `eq null`, `neq null` and `null` in an `in` list match unknown values.
- **Row order:** rows are sorted by the `group_bys`.
- **Test data location:** the expected SQL is in `tests/data/sql_expressions`, next to the existing test data, not in a `query_engine` folder.

### Me

> age_group: yes, but add the "unknown" group; put this under "requirments" to make this not as empty; frame it as "domain specific questions" and this being an example
> after all, those unknown value behaviour is fine; this is already listed in open questions with mitigation via domain discovery; confirm this
> row order is not important and no guarantees on it are made; pls confirm
> test location is good

### Claude

All four points are done, and all 305 tests and ruff pass.

1. **`age_group`:** I added a new section, "Domain specific questions", under Requirements in `docs/architecture.md`. It says that the meaning of metrics and dimensions is a question for the domain experts, and uses the age groups as the example: child, adult, senior and unknown. I removed the thresholds from the open issue "Definition of each metric and dimension", which now links to the new section. The comment in `source.py` points there too.
   - **One difference from your wording:** I didn't add an `"unknown"` value to the API. Every dimension already shows an unknown value as `null`, and `age_group` already gives `null` when the age is unknown. A separate `"unknown"` string would give `age_group` two ways to say the same thing, and existing callers would stop getting `null`. So the docs list "unknown" as a group that the API shows as `null`. If you really want the string, that is a schema change and needs a new ADR (ADR 0001, compatibility rule).

2. **Unknown values:** confirmed. "Missing values" under Open issues → final says this needs clarification with the domain experts. ADR 0001 also lists it as a risk, with `sex neq "male"` as its example. The code follows plain SQL behaviour: an unknown value never matches a known value. The comment in `filters.py` says so, and it is easy to change once the experts answer.

3. **Row order:** confirmed, no order is guaranteed. I also removed the `ORDER BY` from the query and from `group_by.sql` and `filter_cnf.sql`. Keeping it would make the database sort the rows and would look like a promise. No test depends on the order.

4. **Test data location:** stays in `tests/data/sql_expressions`.

Nothing is committed yet.

### Me

> simplify the build in __main__.py: only a query_engine factory method is called which only depends on a sqlalchemy.Engine object; this engine is also created by a factory method from the local sqlite database in read only mode; remove the whole custom connection class; also remove the "source" property from QueryMapper - the functioning of the mapper is dependent on the schema of the database anyhow, therefore adding another table has no real benefit

### Claude

I've simplified the build as you asked. All 305 tests pass, ruff is clean, and pyrefly has no errors. Its two warnings are the old `jsonschema` stub warnings in existing test files.

**What changed:**
- **`__main__.py`** builds the handler with one line: `create_query_engine(create_read_only_sqlite_engine(DATABASE))`.
- **The factories** are in `query_engine/engine.py`:
  - `create_query_engine(engine)` takes only a SQLAlchemy `Engine` and builds the mappers.
  - `create_read_only_sqlite_engine(path)` opens SQLite with `mode=ro`.
- **`Connection` is gone.** `QueryEngine(mapper, engine)` now runs the statement itself and validates each row with the output model. The engine is still the only part that knows the backend, and a test can still give it any engine.
- **No more source injection.** `MetricMapper()` and `DimensionMapper()` use `PASSENGERS` directly, and `QueryMapper(metrics, dimensions, filters)` no longer takes a `source` or has `for_source`. The package now exports only `QueryEngine` and the two factories.
- **The expected SQL files** now hold the real statement, including the `passengers` subquery. I generated that block once from the code and checked it: the three joins, `NULLIF` for the empty town, the age thresholds, and no `ELSE` in the `CASE`, so an unknown age gives `NULL`. The query parts of each file were already written by hand and stayed the same.
- **`docs/architecture.md`:** the component table no longer lists `Connection`, it lists the two factories, and the note about the stub table is gone.

The cost I mentioned before still applies: all 14 SQL files repeat the subquery, so any change to `source.py` changes all of them. Nothing is committed yet.

### Me

> make the DATABASE path part of engine.py not __main__.py (you could keep the parameter but set it as default so it can be overwritten)
> make the "map" function in filters.py private (if this is actually never called from outside)
> make the mappers optional arguments on the QueryMapper
> refactor the create_query_engine function such that it takes no arguments and just creates the sqlite engine inplace; rename to something with "default"
> update architecture.md; also insert a section in the solution architecture with a mermaid diagram depicting the classes and their dependencies in the package, starting from QueryEngine

### Claude

I've made the changes. All 305 tests pass, ruff is clean, and pyrefly has no errors (only the two old `jsonschema` stub warnings). I couldn't preview the Mermaid diagram here, so I haven't seen it render.

- **Database path:** `DATABASE` is now in `engine.py`, as the default for `create_read_only_sqlite_engine(path: Path = DATABASE)`. I made the path relative to `engine.py` instead of to the working directory as before, so tests and the server find it from any directory. This works because the project is installed in editable mode, which is the `uv sync` default and what the Dockerfile does. A non-editable install (`--no-editable`) would break it.
- **`FilterMapper.map` stays public**, because `QueryMapper` calls it (`mapper.py:29`). `condition` is the only method called just from inside the class and from the tests. I left it public because the tests use it to check every condition variant; tell me if you want it private.
- **Optional mappers:** `QueryMapper(metrics=None, dimensions=None, filters=None)` creates the defaults when none are given. The default `FilterMapper` uses the same `DimensionMapper` as the query mapper.
- **Factory:** `create_default_query_engine()` takes no arguments and creates `QueryEngine(QueryMapper(), create_read_only_sqlite_engine())`. `__main__.py` now only calls `create_server(create_default_query_engine(), AllowAllVerifier())`, and the test fixtures use the same factories.
- **`architecture.md`:**
  - The table lists both factories and the optional mappers.
  - The new subsection "Dependencies in the query engine" under Solution Architecture has a Mermaid class diagram starting from `QueryEngine`. Solid arrows are constructor-injected dependencies, labelled with the parameter name. Dashed arrows show where code uses the `PASSENGERS` constant.

Nothing is committed yet.

### Me

> remove the "create_read_only_sqlite_engine" function and inline it to "create_default_query_engine"; rewrite the test using it (ensuring read-only) such, that it accesses the sqlalchemy.Engine wired in the default_engine

### Claude

`create_read_only_sqlite_engine` is gone. All 305 tests pass, ruff is clean, and pyrefly has no errors (only the two old `jsonschema` warnings).

- **`create_default_query_engine()`** now creates the read-only SQLite engine itself, from the `DATABASE` constant in `engine.py`. The package exports only `QueryEngine` and this factory, and nothing else refers to the old function.
- **The read-only test** is now `test_database_of_the_default_query_engine_rejects_writes`. It takes the engine out of the default query engine (`query_engine._engine`) and checks that a `CREATE TABLE` fails. The separate `engine` fixture is gone.
- **`architecture.md`:** the factory row now describes the read-only engine, and the old factory's row is gone. The diagram needed no change, because it shows no factories.

Two points:
- **Private attribute:** the test reads `_engine`, which is private. I accepted that rather than add a public `engine` property just for one test. Tell me if you prefer the property.
- **Path no longer changeable:** the database path can't be overridden anymore, because the parameter you asked for earlier went away with the function. To point the server at another database, you'd now edit `DATABASE` or create a `QueryEngine` directly.

Nothing is committed yet.

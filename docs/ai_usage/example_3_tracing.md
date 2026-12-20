# Example 3: Move tracing out of the control flow

The text is verbatim. Intermediate progress messages and tool output are left out. `[…]` marks an omission.

### Me

> is it expected that the traces conatin no information about input/output?

### Claude

Partly. Leaving out the values is intended, but the traces should contain more than they do now.

**What ADR 0008 asks for** (`docs/adrs/0008-use-opentelemetry-traces-for-observability.md`):
- Spans must not contain input values or result rows. So you should not see filter values (for example `age >= 60`) or query results. This is deliberate, for privacy.
- Spans should contain the names of the metrics and dimensions, for example `survival_rate` and `pclass`.
- There should be child spans for validation, query building and database access. The database span comes from the SQLAlchemy instrumentation.

**What the code does now:**
- `src/titanic_mcp/tracing.py` only sets up the provider and exporter. The only span is FastMCP's `tools/call query` span, plus `enduser.id`.
- No code adds the metric or dimension names to the span.
- There are no child spans, and the SQLAlchemy instrumentation is not installed. `pyproject.toml` lists only `opentelemetry-sdk` and the OTLP exporter.

So in Jaeger you get one flat span per call. It has timing and an error status, but it does not show what was queried or where the time went.

**Also note:** ADR 0008 is still untracked in git, so it may be a draft. If the scope is open for discussion, I'd suggest this:
1. Add `opentelemetry-instrumentation-sqlalchemy`. You get the database span with the SQL text, which uses placeholders and not values. Add the test the ADR asks for, which checks that no values get into the SQL text.
2. On the tool span, add the metric, dimension and filter-dimension names as attributes. This is a few lines in the tool handler and gives most of the value.
3. Leave out separate validation and query-building spans for now. Both steps are in-process and take microseconds, so they add noise but almost no information. If you agree, change the ADR to match.

Should I implement points 1 and 2 and change the ADR as point 3 says?

### Me

> yes

### Claude

The traces now show what a call asked for and where its time went. Filter values and result rows still stay out of the spans. All 311 tests pass, and ruff and pyrefly report no errors.

**One change from the plan we agreed:** I did not use the OTel SQLAlchemy instrumentation package. I installed it and then removed it, for three reasons:
- Its `instrument()` call patches SQLAlchemy globally and loads `sqlalchemy.ext.asyncio`. That needs the extra `greenlet` package, and we do not use asyncio.
- It instruments only once per process, so only the first engine would get spans.
- The per-engine alternative is internal API and needs a metrics counter.

In its place, I wrote a small span of our own in the query engine. It adds no dependency and fits the dependency injection. `pyproject.toml` and `uv.lock` are unchanged.

**What changed:**
- **`src/titanic_mcp/server.py`:** the `tools/call query` span gets three new attributes: `titanic_mcp.query.metrics`, `titanic_mcp.query.group_bys` and `titanic_mcp.query.filter_dimensions`. They hold names only, never filter values.
- **`src/titanic_mcp/query_engine/engine.py`:** a child span `database query` with the SQL text in `db.query.text`. The text has placeholders, not values.
- **`tests/titanic_mcp/test_tracing.py`:** new tests for the names on the tool span, and for a database span under the tool span with no filter values in its SQL. The in-memory client also creates a span named `tools/call query`, so the tests now select the server span.
- **ADR 0008:** now says there are no spans for validation and query building, and records the instrumentation package as a rejected alternative. You may want to read this before you commit the ADR, because it was still untracked.
- **`docs/architecture.md`:** the tracing test description now matches.

`uv remove` also took the notebook packages out of `.venv`. I ran `uv sync --all-groups` to put them back.

To see the new attributes and the database span in Jaeger, run `scripts/demo.sh --force-recreate`. Docker Compose has to be installed first.

### Me

> do not insert the tracing code directly to the control flow

### Claude

I moved the tracing code out of the control flow. `server.py` and `engine.py` are back to their committed state, with no tracing code. All 311 tests pass, and ruff and pyrefly report no errors.

**How it works now** (`src/titanic_mcp/tracing.py`):
- **`traced(handler)`** is a decorator that keeps the `Handler` interface. It adds the metric, group-by and filter-dimension names to the tool span. It then runs the handler in a child span called `query engine`.
- **`configure_tracing(...)`** now also registers a SQLAlchemy event listener (`before_cursor_execute`). The listener adds the SQL text to the current span as `db.query.text`. The text has placeholders; the values are in a separate parameter, which is not recorded.
- **`__main__.py`** connects them: `create_server(traced(query_engine), ...)`. The tests wrap the handler the same way.

**Trade-offs:**
- The `query engine` span covers query building and the database call together, not only the database call. Query building takes microseconds, so in practice the span shows the database time.
- The listener is on the `Engine` class, so it applies to every engine in the process. That is harmless here: there is one engine, and without a tracer provider the listener is never registered.

I updated ADR 0008 and `docs/architecture.md` to match. I also saved a memory note: put cross-cutting concerns like tracing in decorators or event listeners, not inline.

### Me

> I like the concept applied to the handler; build the same for the query engine (wrap it in a traced instance) and apply it in the default factory

### Claude

The SQLAlchemy engine now gets its tracing from a wrapper too, applied in `create_default_query_engine`. All 311 tests pass, and ruff and pyrefly report no errors.

I took "query engine" to mean the SQLAlchemy engine inside our `QueryEngine`. Our own `QueryEngine` is already wrapped, because it is the handler. If you meant something else, tell me.

**What changed:**
- **`traced_engine(engine)`** in `tracing.py` registers the SQL text listener on one engine instance and returns that engine. `configure_tracing` no longer registers the global listener on the `Engine` class.
- **`create_default_query_engine`** now builds its engine as `traced_engine(create_engine(...))`. Without a tracer provider, the listener writes to a span that records nothing, so it costs almost nothing.
- **`traced` is now called `traced_handler`**, so the names of the two wrappers match. `__main__.py` and the tests use the new name.
- **ADR 0008, `docs/architecture.md` and my memory note** now describe this pattern: wrap the instance where it is built, and use no global listeners.

I did not write a proxy class around SQLAlchemy's `Engine`. It would have to copy most of that class's large API. A listener on the instance gives the same "traced instance" with three lines.

The two spans are unchanged: `tools/call query` with the query names, and the child span `query engine` with `db.query.text`.

### Me

> [screenshot of the trace]
> why is there no info on the input?

### Claude

I couldn't see your screenshot, but the server traces the input correctly over HTTP too. I sent the same kind of calls as `scripts/demo.sh` through the real HTTP app and looked at the spans:

| Call | `tools/call query` span | `query engine` child span |
|---|---|---|
| Valid (`survival_rate` grouped by `pclass`) | `titanic_mcp.query.metrics`, `group_bys`, `filter_dimensions` | yes, with `db.query.text` |
| Invalid (`metrics: ["unknown"]`) | no query attributes, status ERROR | none |

There are two likely reasons why your trace showed nothing:

1. **You opened the trace of the invalid call.** The demo sends it last, so Jaeger lists it at the top, marked red. FastMCP rejects the input during validation, before our handler runs. So `traced_handler` never runs, and there are no query attributes and no child span. This is by design: invalid input is untrusted text and can contain any values, so it must not go into a span (ADR 0008). The span still shows the error status. Open one of the other three traces of the `titanic-mcp` service; those should have the attributes.
2. **The container still runs an old image.** `demo.sh` builds with `--build`. But if the old stack was still up or the build failed, Jaeger shows spans from the previous code. Run `scripts/demo.sh --force-recreate` to make sure.

If neither explains it, paste the span's attributes as text, or attach the screenshot again. Then I can see which span it is.

### Me

> ok, that worked
> now check the adr 0008 if up to date

### Claude

I found one real conflict between ADR 0008 and the code, plus several outdated points.

**Conflict with the ADR: invalid input values do get into spans.** When validation fails, FastMCP writes the pydantic error to the span. It goes into the status description and into an `exception` event with the full stack trace, and both contain the raw input, for example `input_value='unknown'`. An invalid filter value, such as an age of `-5` or a misspelled town, would therefore appear in Jaeger. That breaks "Spans must not contain input values". `mask_error_details` does not help, because it masks only the response to the caller.

**Outdated or wrong points in the ADR:**
1. "The code uses the OTel API only" is wrong. `tracing.py` and `__main__.py` use the SDK and the OTLP exporter. Correct is: server and query engine use the API only, and the entry point sets up the SDK.
2. "Configures export with the standard `OTEL_*` variables" is only partly true. `__main__.py` turns on export only for `OTEL_TRACES_EXPORTER=otlp`. Other values, such as `console`, do nothing.
3. "The factories wire them in" is vague. The entry point and `create_default_query_engine` do this, as the next two bullets already say.
4. The sentence about why validation and query building get no spans is in the `traced_engine` bullet. It belongs in a bullet of its own.
5. "Spans contain only the names of metrics and dimensions" is incomplete. Spans also contain the SQL text with placeholders, the caller as `enduser.id`, and FastMCP's own attributes.
6. The follow-up work is done: there is an exporter package, the Dockerfile has the settings, and the tests use an in-memory exporter. Only logs and metrics are still open, and `architecture.md` already lists them.
7. The SQLAlchemy alternative says "Per engine, it works only for the first engine". More precise is: it instruments only once per process, so a call for a second engine does nothing.
8. Invalid calls are not described. They get an error span with no query attributes and no child span.

I would correct points 1 to 8 directly in the ADR. For the conflict, you need to decide how to handle it.

### Claude (question)

When a tool call fails validation, FastMCP puts the raw invalid input into the span (status description and exception event). ADR 0008 forbids input values in spans. How should we handle this?

- **Redact in exporter (Recommended)**: Wrap the span exporter in tracing.py: for error spans, drop the status description and the exception message and stack trace. Keep error.type. About 15 lines, plus a test. The ADR rule stays strict.
- **Accept and document**: No code. The ADR records it as an accepted risk: the inputs are only categories and ages, and only invalid input is affected.
- **Only fix the ADR now**: Correct points 1 to 8 only. Decide about error spans later, as an open point in the ADR.

### Me

> Accept and document

### Claude

ADR 0008 is now up to date, and it records your decision on error spans. I only changed the text; no code changed.

**Corrections:**
- **SDK and API:** server and query engine use the OTel API only. The entry point sets up the SDK, and only when `OTEL_TRACES_EXPORTER=otlp`.
- **Wrappers:** they are now listed as sub-points under the rule "tracing code stays out of the control flow". Each one says where it is applied. The reason why validation and query building get no spans is now a bullet of its own.
- **What spans contain:** our attributes hold only names and SQL text with placeholders. FastMCP adds the caller as `enduser.id`.
- **SQLAlchemy alternative:** it now says the package instruments only once per process.
- **Follow-up work:** removed, because it is done. Logs and metrics stay as open points in `docs/architecture.md`.
- **Demo:** a new positive consequence says that `scripts/demo.sh` shows the traces locally in Jaeger.

**New accepted risk (your decision):** when validation fails, the handler does not run. The tool span then has no query attributes and no child span. FastMCP writes the validation error to the span, and that error message includes the invalid input value. The ADR accepts this, because only invalid input is affected and the input holds only categories and ages. If the input ever gets sensitive fields, the ADR says to redact these spans, for example with a wrapper around the exporter.

I also checked `docs/architecture.md` and ADR 0002 against the new text, and they need no changes. ADR 0008 and ADR 0009 are still untracked in git.

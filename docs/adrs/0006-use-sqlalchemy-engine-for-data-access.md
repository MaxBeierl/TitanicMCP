# 0006. Use the SQLAlchemy engine for data access

## Context and assumptions
The data access component runs a statement and returns rows. The database is a SQLite file that the application never changes (see `docs/architecture.md`). We want a standard tool, and the database may change later.

## Decision
We use a SQLAlchemy engine and connection to run the statement from [ADR 0005](./0005-use-sqlalchemy-core-as-query-builder.md).

- The engine opens SQLite read-only (`file:...?mode=ro`, `uri=true`). The database itself then blocks writes, in addition to the validation.
- The data access component receives the engine through its constructor (dependency injection).
- Tests run on the actual SQLite file.

Rationale: SQLAlchemy takes the Core statement directly. The database driver is only a connection URL. A move to another database needs a new URL and driver, not a new access layer.

## Alternatives
- **`sqlite3` from the standard library**: no dependency. Not chosen. It ties the code to SQLite, and we would compile statements to text and parameters by hand.
- **pandas `read_sql`**: not chosen. Requires an additional dependency and a Statement-to-text step.

## Consequences
- Positive: one library for building and running.
- Positive: the connection pool is part of SQLAlchemy.
- Follow-up work: decide the sync or async API dependent on context. A sync call must not block the event loop.

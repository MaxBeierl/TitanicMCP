# 0005. Use SQLAlchemy Core as the query builder

## Context and assumptions
The query builder turns validated input into a SQL statement (see `docs/architecture.md`).

- Agents never send SQL. Strings from users must never become part of the SQL text.
- The data is in SQLite today. A server database may follow, so we want to avoid vendor lock-in.

## Decision
We use SQLAlchemy Core (the expression language, not the ORM) to build statements in code.

- Values are always bound parameters. We write no f-strings or string concatenation for SQL.
- ANSI-SQL: We use only standard constructs like `count`, `avg`, `sum`, `case`, `cast`, comparison operators, `IN`, `GROUP BY`.

Rationale: SQLAlchemy is the standard in Python. It handles quoting and parameters, and the same expression compiles for many databases.

## Alternatives
- **Handwritten SQL strings with f-strings**: simple. Not chosen. It risks SQL injection and is hard to extend.
- **Handwritten SQL with fixed templates and parameters**: safe for values, but dimension and metric combinations need string assembly again.
- **sqlglot**: builds and transpiles SQL between dialects. Not chosen. It has no execution layer, so we would need a second library, and SQLAlchemy is more widely used.
- **PyPika**: a small query builder. Not chosen. It has fewer users, and SQLAlchemy also covers execution (see [ADR 0006](./0006-use-sqlalchemy-engine-for-data-access.md)).

## Consequences
- Positive: no SQL text from user input. Adding a metric adds one expression.
- Positive: statements are easy to test without a database, by inspecting the compiled SQL.
- Risks: databases differ in details even for standard SQL, for example integer division in `avg` or `survival_rate`. We test every metric against the target database (SQLite today).
- Follow-up work: define the metrics and dimensions, including null handling (see open issues in `docs/architecture.md`).

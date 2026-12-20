# Example 2: Let the AI challenge my ADR

The text is verbatim. Intermediate progress messages and tool output are left out. `[…]` marks an omission.

### Me

> do research on OSI/ossi; please fix the link to docs/ards; keep solution architecture empty; challenge me on my ADR

### Claude

I fixed the link in `docs/architecture.md`. It now reads `[docs/adrs](./adrs)`. Your earlier fix pointed at `docs/adrs` from inside `docs/`, which resolves to `docs/docs/adrs`. I left "Solution Architecture" as it was.

## What OSI is
"Apache OSSI" doesn't exist. The project is **Apache Ossie (incubating)**, the new name for Open Semantic Interchange (OSI). The rename was announced in July 2026, to avoid clashes with other projects called OSI.

- **Format, not engine.** It's a vendor-neutral YAML/JSON specification for exchanging semantic definitions (datasets, metrics, dimensions, relationships). It isn't a runtime that serves queries.
- **Maturity.** There's no Apache release yet, and it isn't at 1.0, so breaking changes are possible. The only released spec version is 0.1.1 (December 2025, under the old name), and the Python SDK is at 0.3.0.dev0. Your "0.3.x" is the SDK.
- **Query interface.** The relational query interface is still a draft, and access control isn't in the spec yet.
- **Ecosystem.** There are converters for dbt, GoodData and Salesforce. Snowflake and dbt 1.12 can read Ossie files.

Sources: [Apache Ossie](https://ossie.apache.org/), [apache/ossie](https://github.com/apache/ossie), [Snowflake on the rename](https://www.snowflake.com/en/blog/apache-ossie-open-semantic-interchange-incubator/), [Atlan](https://atlan.com/know/ai-agent/semantic-layer/what-is-open-semantic-interchange/), [AKKO](https://akko-ai.com/en/blog/apache-ossie-first-model/).

## Challenges to the ADR

1. **The reason for rejecting option 1 is weak.** "No query engine yet" implies one is coming. Ossie is an interchange format, so it will probably never be the engine. The honest reason is that it's a definition format, not an interface, and it's immature.

2. **Options 1 and 3 aren't alternatives.** They sit at different layers. Your query tool is the interface, and Ossie could be the format that defines the metrics behind it. You could write the metric definitions as Ossie YAML later and keep the query tool. Say so in the ADR, or explain why you won't.

3. **Option 3 is a home-built semantic layer.** You'd own the metric definitions, the join logic and the filter language. The ADR lists this as a risk but doesn't say why you accept it.

4. **"One tool" isn't true yet.** Agents need to discover which metrics, filters and dimensions exist. That means a `list_metrics` tool or MCP resources, or an enum in the input schema. Decide which, because it changes the interface.

5. **Missing alternative: read-only text-to-SQL.** For a database task this is the obvious option. You probably reject it for zero trust and predictability, but the ADR doesn't say that.

6. **Is a generic query tool better for agents here?** Titanic is one small table. Three to five specific tools are often easier for an LLM to call correctly than a `filters` DSL. Why does generality win at this size? "Scalable" is an argument for later, not for now.

7. **The filter language is undefined.** Which operators? Are OR and nesting allowed? How are limits and sorting handled? These decide whether the tool stays simple or turns into a query language.

8. **Production concerns are absent:**
   - Row limits and pagination, so results fit the agent's context.
   - Timeouts.
   - Schema versioning, since "extend over time" will eventually break callers.
   - Authorization per metric.

9. **"Checked by structured input" covers only metrics.** Dimensions and filter columns need an allowlist too, and queries must be parameterized. Otherwise this is not a safe interface.

10. **Terminology.** The ADR title says "single query tool" but you called it a hybrid. A hybrid of what? Pick one name.

Items 1, 2, 4, 5 and 9 would improve the ADR most. Want me to rewrite it with them? The skill says to ask before editing an existing ADR. I'd also change "OSI" to "Apache Ossie (formerly OSI)" in the Alternatives section.

### Me

> yes fix naming; 1. correct it; 2. option 1 is also rejected due to multiple options in ossi which will not be supported by our server; 3. we do not expose the layer, only the options, so no join... logic transparent; 4. what would you recommend? Discovery by schema or by dedicated tool?; 5. yes, add this too and reject for your (obvious) reasons; 6. it is here, since titanic is only used for demonstration purposes; 7. sketch out a basic idea, using Konjunktive Normalform (top level "and", nested "or"), 8. this is not part of adr, 9. the whole input should be checked! also add to implications that only extensions of the schema, due to compatibility are allowed

### Claude

I rewrote `docs/adrs/0001-use-single-query-tool-for-mcp-interface.md` with your points.

## What changed
- **Naming:** it now says "Apache Ossie, formerly OSI".
- **1 and 2:** the reasons for rejecting Ossie are that it's a definition format and not a query interface, that it's unreleased and below 1.0, that its query interface is a draft, and that it offers many options we won't support.
- **3:** the ADR now says that joins and other data-model details stay inside the server and aren't exposed.
- **4:** I chose discovery by schema. See the recommendation below.
- **5:** I added read-only text-to-SQL as a rejected alternative. The reasons are zero trust, no way to validate free-form queries, unsafe or expensive queries, drifting metric meaning, and hard testing.
- **6:** the context now says that Titanic is only a demonstration.
- **7:** I added a CNF sketch and a worked example. The top level is an AND of clauses, each clause is an OR of conditions, and each condition has a dimension, operator and value.
- **8:** left out, as you asked.
- **9:** the whole input is validated against a JSON schema, and unknown fields are rejected. Queries are built from validated input with parameters. A compatibility rule says the schema may only be extended, and a breaking change needs a new ADR.

## Recommendation on discovery
Use the schema, with metrics and dimensions as enums that carry descriptions.
- **One source of truth.** The list that validates input is the same list agents read, so the two can't drift apart.
- **No extra tool call, and the "one tool" claim holds.**
- **The cost is a bigger tool schema as the lists grow.** Adding a `describe` tool later is a compatible extension.

I wrote the ADR this way. If you prefer a dedicated tool, tell me and I'll change it.

## Things to check
- **Example values.** The metric `survival_rate`, the dimension `age_group` and its values are made up for illustration. Adjust them once you've defined the real ones.
- **Operators.** I listed `eq`, `neq`, `lt`, `gt` and `in` as examples, not a final set.
- **`docs/architecture.md`.** Someone added a no-row-level-security assumption there. That matches the ADR, so I didn't need to change anything.

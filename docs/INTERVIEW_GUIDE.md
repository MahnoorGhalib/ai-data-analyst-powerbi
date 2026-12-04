# Interview guide: AI Data Analyst + Power BI

## 30-second summary

> "I built a text-to-pandas analyst. The LLM only sees the schema and writes pandas code. The code is checked against an AST allow-list and runs in a separate process with restricted built-ins, a copy of the data and a time limit. If it fails, the LLM gets the error and one retry. The result table picks a chart by its shape, and a second LLM call writes an insight from that table only, which is then number-checked against the table. The same data is modelled as a star schema with 17 DAX measures for Power BI. It runs on Gemini, Ollama or an offline demo LLM, with 32 offline tests in CI."

## Code walk-through

**`analyst.py`**
- `load_csv` reads the file and converts columns named `*date*`/`*time*` to datetimes if over 90% parse.
- `describe_schema` gives one line per column: type plus min/max or example values. This is the only view of the data the code-writing LLM gets.
- `Analyst.ask`: code prompt → `extract_plan` (JSON, or a ```python block as a fallback) → `run_code`. On error it sends the fix prompt, up to `max_fixes` (1). Then `choose_chart` → insight prompt with the first 30 rows as CSV → `check_numbers`.
- `choose_chart`: a time-like first column (date dtype, name like month/week, or `YYYY-MM` values) gives a line chart; ≤ 40 category rows give a bar chart; one value gives no chart.
- `check_numbers`: extracts numbers from the insight (dates removed), then accepts them if they are table values, column totals or averages, shares (`100·v/total`), or percentage changes between two values, within rounding tolerance. Small integers (≤ 12) and numbers in labels or the question are allowed. Everything else is returned as unverified.

**`sandbox.py`**
- `check_code` parses the AST and walks it. Allowed: assignments, expressions, calls, attributes, comprehensions, lambdas, f-strings. Not allowed: import, def, class, for, while, with, try, global. Blocked: names starting with `_`, dangerous built-ins (`open`, `eval`, `getattr`...), and attributes like `read_*`, `to_*` (except safe ones like `to_period`), `eval`, `query`, `pipe`, `io`, `lib`, `format`.
- `_execute` runs the code with `__builtins__` set to a small dict. If the last statement is an expression, its value is the answer, like in a notebook.
- `run_code` uses a `spawn` process (the same on Windows and Linux), a queue and a timeout. On timeout the process is killed.
- `to_table` normalises scalars, Series and DataFrames, keeps named group-by indexes, drops leftover sort indexes and rounds floats.

**`demo.py`**: a rule-based stand-in for the LLM. It matches question words to column-name tokens (words after "by" count most), picks sum/mean/count, handles "top N", "monthly/quarterly" and "how many", and writes the insight from the table.

**`scripts/make_demo_data.py`**: a seeded generator: 22 products, 180 fictional customers, 880 orders over 2024–2025 with seasonality. It writes both the flat CSV and the star schema.

**`powerbi/`**: the fact table plus date, product, customer and channel dimensions; measures for revenue, margin, AOV, repeat customers, YoY, YTD, 3-month rolling average, rank and share.

## Likely questions

**Why not let the LLM answer directly?**
LLMs can't reliably add up thousands of rows and they make up plausible numbers. Code is exact and checkable. The LLM does what it's good at, translating language into code.

**Is the sandbox really safe?**
It's defence in depth for a single-user tool: the static allow-list blocks the obvious escapes, and process isolation plus a timeout limits damage and runaway code. It isn't a hard security boundary. Python sandboxes have a long history of escapes. For a multi-user server, I'd run the worker in a container with no network, a read-only filesystem, and CPU and memory limits (or use DuckDB SQL with a read-only connection).

**Why pandas and not SQL?**
For CSV uploads, pandas needs no setup. The same pattern works with text-to-SQL on DuckDB or a warehouse, and there a read-only database user is an even stronger guardrail.

**How do you evaluate it?**
A question set with expected result tables. I'd measure execution success, exact-match of the table against a reference query, how many unverified numbers appear per insight, and the retry rate.

**Why a star schema for Power BI?**
The VertiPaq engine and DAX are designed for it. Filters flow from dimensions to the fact table, the date table enables time intelligence (`SAMEPERIODLASTYEAR`, `TOTALYTD`), and measures stay simple and fast.

**Explain one DAX measure.**
`Repeat Customers` filters the distinct customers to those whose `DISTINCTCOUNT(order_id)` is greater than 1. The `CALCULATE` inside `FILTER` triggers context transition, so the count runs per customer.

# 📊 AI Data Analyst + Power BI

**Service: AI-powered reports and dashboards.** Upload a CSV, ask a question in plain English, and get a table, a chart and a short written insight. Every number comes from real pandas code that you can see, never from the AI's memory. The same data also comes as a Power BI star schema with ready-made DAX measures.

![Demo](assets/demo.gif)

## The business problem

"Which region sold the most last quarter?", "What are our top 5 products?", "Is revenue going up?" Managers ask these every week and wait days for someone to build a pivot table. Generic AI chat tools are fast, but they guess numbers, and nobody can check how they got them. This tool answers in seconds, shows the exact code behind each number, and checks that the written insight only uses numbers from the result.

## What it does

1. **Reads your CSV** and turns date columns into real dates.
2. **Sends only the column names, types and example values to the LLM**, never the whole file.
3. **The LLM writes pandas code** for the question and suggests a chart type.
4. **The code is checked, then run in a restricted sandbox:** no imports, no loops, no file, network or system access, and a time limit. If the code fails, the LLM gets the error and one chance to fix it.
5. **Shows the code, the result table and a chart.** The chart type comes from the shape of the result: line for time, bar for categories.
6. **Writes a 2–3 sentence insight** from the computed table only, then **checks every number** in it against the table and flags any number it can't trace.

## Architecture

```mermaid
flowchart LR
    CSV([CSV upload]) --> L[Load + detect dates]
    L --> S[Schema only<br/>columns, types, examples]
    Q([Question]) --> C[LLM writes pandas code]
    S --> C
    C --> G{AST safety check<br/>no imports, files, network}
    G -->|blocked| F[LLM fixes code<br/>max 1 retry]
    G -->|ok| R[Run in separate process<br/>tiny built-ins, time limit]
    R -->|error| F
    F --> G
    R --> T[Result table + chart]
    T --> I[LLM writes insight<br/>from the table only]
    I --> N{Numbers check<br/>every number in the table?}
    N --> A([Code + table + chart + insight])
    CSV -.-> P[(Power BI star schema<br/>fact + 4 dimensions)]
```

![Screenshot](assets/screenshot.png)

| Part | File | What it does |
|---|---|---|
| Analyst | `src/data_analyst/analyst.py` | Question → code → run → chart → insight → numbers check |
| Sandbox | `src/data_analyst/sandbox.py` | AST allow-list, blocked functions, separate process with time limit |
| Prompts | `src/data_analyst/prompts.py` | Code prompt (JSON reply), fix prompt, insight prompt |
| LLM | `src/data_analyst/llm.py` | `complete(system, user)` for Gemini, Ollama or demo |
| Demo LLM | `src/data_analyst/demo.py` | Offline, rule-based: maps question words to columns |
| Web app | `app.py` | Upload CSV, example questions, code, chart, table, insight, CSV download |
| CLI | `src/data_analyst/cli.py` | `data-analyst "question" --csv file.csv` |
| Demo data | `scripts/make_demo_data.py` | Fictional shop: 1,883 order lines, 880 orders, 2024–2025 |
| Power BI | `powerbi/` | Star-schema CSVs, 17 DAX measures, step-by-step dashboard guide |

### Power BI dashboard

The same demo data comes as a ready-to-load star schema in [`powerbi/data/`](powerbi/data), with 17 DAX measures in [`powerbi/measures.dax`](powerbi/measures.dax):

```mermaid
erDiagram
    fact_sales }o--|| dim_date : date_key
    fact_sales }o--|| dim_product : product_key
    fact_sales }o--|| dim_customer : customer_key
    fact_sales }o--|| dim_channel : channel_key
```

The finished dashboard is in [`powerbi/brightleaf_sales_dashboard.pbix`](powerbi/brightleaf_sales_dashboard.pbix) (open it with Power BI Desktop, free):

![Power BI dashboard](assets/powerbi_dashboard.png)

[`powerbi/GUIDE.md`](powerbi/GUIDE.md) walks through building it step by step: loading the tables, relationships, the date table, the measures and each visual with its exact size and position.

## Setup

Requires Python 3.10+.

```bash
git clone https://github.com/MahnoorGhalib/ai-data-analyst-powerbi.git
cd ai-data-analyst-powerbi
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[ui,dev]"
cp .env.example .env               # Windows: copy .env.example .env
```

Pick **one** LLM in `.env`:

| Option | Cost | Steps |
|---|---|---|
| **Gemini** (default) | Free tier | Get a key at [Google AI Studio](https://aistudio.google.com/apikey) and set `GOOGLE_API_KEY` |
| **Ollama** | Free, runs locally | Install [Ollama](https://ollama.com), run `ollama pull llama3.1:8b`, then set `LLM_PROVIDER=ollama` |
| **Demo** | Free, offline | Set `LLM_PROVIDER=demo` (rule-based, handles simple "X by Y", "top N", "monthly" and "how many" questions) |

> Only the column names, types and a few example values are sent to the LLM, plus the small result table for the insight. For confidential data, use **Ollama**: then nothing leaves your computer. Gemini's free tier is for demo data only, because Google may use free-tier prompts to improve its products.

## Usage

```bash
streamlit run app.py                                     # upload a CSV in the sidebar, then ask
data-analyst "revenue by region" --provider demo         # command line, fictional demo data
data-analyst "top 5 products by revenue" --csv my.csv    # your own CSV
python scripts/make_demo_data.py                         # rebuild the demo + Power BI CSVs
```

Example output (demo mode):

```text
--- Code (runs in the restricted sandbox) ---
result = (df.groupby("region", as_index=False)["revenue"].sum().round(2)
          .sort_values("revenue", ascending=False))

--- Result ---
region  revenue
 South 71210.55
  East 57444.05
  West 55384.75
 North 48993.50

--- Insight ---
South leads with 71,210.55 revenue, 30.6% of the total in this table. The lowest is North with 48,993.50.

Numbers check: every number in the insight comes from the result table.
```

## Tests

```bash
pytest -q          # 32 tests, fully offline
ruff check .
```

The tests check that 16 kinds of unsafe code are blocked before anything runs (imports, file reads and writes, `eval`, `query`, dunder access, loops, `str.format` tricks). They also check that safe code gives the same numbers as plain pandas, that runaway code is stopped by the time limit, and that the sandbox can't change the original data. Other tests cover the one-retry fix loop, that unsafe LLM code is never run, that the numbers check catches invented numbers, the chart choice, and that the star-schema CSVs match the flat file (same revenue total, every key found).

**Not tested automatically:** the Streamlit UI and live Gemini/Ollama calls. The demo LLM only answers simple questions; real questions need Gemini or Ollama.

## Design decisions

- **The LLM writes code, it never does maths.** LLMs are bad at adding up 1,883 rows and good at writing a `groupby`. Running the code gives exact numbers, and showing it makes them checkable.
- **Two safety layers.** An AST allow-list rejects anything except simple statements and blocks functions that read or write files or evaluate strings. Then the code runs in a separate process with only `df`, `pd`, `np` and a few safe built-ins, on a copy of the data, with a time limit.
- **Schema, not data, goes to the LLM.** Column names, types and a few examples are enough to write the code, and the full file never leaves the machine.
- **Numbers check on the insight.** Every number in the text must be in the result table, or be a share, total, average or change computed from it. Anything else is flagged in the UI.
- **Chart from the result's shape.** Time-like first column → line, small category table → bar, single number → no chart. The LLM's suggestion is only a tie-breaker.
- **Star schema for Power BI.** One fact table plus four dimensions is the model Power BI is built for: simple relationships, a proper date table for time intelligence, and fast measures.

## Limitations

- The sandbox is a strong filter, not a security boundary like a container. For untrusted users on a server, run it inside Docker with no network and memory limits.
- The demo LLM only understands simple questions ("X by Y", "top N", "monthly", "how many"). Complex questions need Gemini or Ollama.
- Very large CSVs (millions of rows) are slow in pandas. For those, use DuckDB or a database.
- The numbers check can't catch a wrong analysis (for example, the wrong column). That's why the code is always shown.
- The `.pbix` uses the CSVs as its source with the paths from the machine it was built on. After cloning, use **Transform data > Data source settings** to point it to your `powerbi/data/` folder before refreshing.

## License

MIT, © 2026 Mahnoor Ghalib

---

**Work with me:** I build AI agents, chatbots and automations like this one for businesses. See my profile: https://github.com/MahnoorGhalib

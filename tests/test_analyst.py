"""Offline tests: the sandbox, the analyst pipeline with the demo LLM, the numbers check and the demo data."""

import pandas as pd
import pytest

from data_analyst.analyst import Analyst, check_numbers, choose_chart, describe_schema, load_csv
from data_analyst.config import REPO_ROOT, Settings
from data_analyst.demo import DemoLLM
from data_analyst.sandbox import UnsafeCodeError, check_code, run_code, to_table


@pytest.fixture(scope="module")
def sales():
    return load_csv(Settings().csv_path)


@pytest.fixture(scope="module")
def analyst(sales):
    return Analyst(DemoLLM(), sales)


# ---------- sandbox: what is blocked ----------
@pytest.mark.parametrize("code", [
    "import os",
    "from pathlib import Path",
    "open('secrets.txt').read()",
    "df.to_csv('out.csv')",
    "pd.read_csv('other.csv')",
    "df.__class__.__bases__",
    "eval('1+1')",
    "df.query('revenue > 10')",
    "__import__('os').system('dir')",
    "for i in range(3): x = i",
    "while True: pass",
    "def f(): pass",
    "np.load('x.npy')",
    "'{0.__class__}'.format(df)",
    "getattr(df, 'to_csv')",
    "pd.io.common",
])
def test_unsafe_code_is_blocked_before_running(code):
    with pytest.raises(UnsafeCodeError):
        check_code(code)
    assert run_code(code, pd.DataFrame({"a": [1]})).error.startswith("Blocked")


def test_safe_pandas_code_runs_and_returns_a_table(sales):
    run = run_code('result = df.groupby("region")["revenue"].sum().round(2)', sales)
    assert run.error is None
    assert list(run.table.columns) == ["region", "revenue"]
    assert run.table["revenue"].sum() == pytest.approx(sales["revenue"].sum(), abs=0.05)


def test_last_expression_is_the_answer_like_a_notebook(sales):
    run = run_code('x = df["revenue"].sum()\nround(x / 2, 2)', sales)
    assert run.table.iloc[0, 0] == pytest.approx(round(sales["revenue"].sum() / 2, 2))


def test_runtime_errors_are_reported_not_raised(sales):
    run = run_code('result = df["no_such_column"].sum()', sales)
    assert run.table is None and "KeyError" in run.error


def test_code_that_runs_too_long_is_stopped():
    slow = "result = sum(sum(range(3000)) for i in range(10**8))"
    run = run_code(slow, pd.DataFrame({"a": [1]}), timeout_s=2)
    assert run.table is None and "longer than 2" in run.error


def test_sandbox_cannot_change_the_original_data(sales):
    before = sales["revenue"].sum()
    run_code('df["revenue"] = 0\nresult = df["revenue"].sum()', sales)
    assert sales["revenue"].sum() == before


def test_to_table_handles_numbers_series_and_sorted_frames():
    assert to_table(5).iloc[0, 0] == 5
    sorted_frame = pd.DataFrame({"g": ["a", "b"], "v": [1.234, 9.0]}).sort_values("v", ascending=False)
    assert list(to_table(sorted_frame).columns) == ["g", "v"]  # no leftover "index" column
    assert list(to_table(pd.Series([1, 2], index=pd.Index(["x", "y"], name="k"), name="n")).columns) == ["k", "n"]


# ---------- analyst pipeline (demo LLM) ----------
def test_revenue_by_region_matches_pandas(analyst, sales):
    answer = analyst.ask("What is the revenue by region?")
    assert answer.error is None
    expected = sales.groupby("region")["revenue"].sum().round(2).sort_values(ascending=False)
    assert answer.table["region"].tolist() == expected.index.tolist()
    assert answer.table["revenue"].tolist() == pytest.approx(expected.tolist())
    assert answer.chart.kind == "bar"
    assert expected.index[0] in answer.insight and not answer.unverified


def test_monthly_revenue_is_a_line_chart_over_24_months(analyst):
    answer = analyst.ask("Show the monthly revenue trend")
    assert answer.chart.kind == "line" and len(answer.table) == 24
    assert ".dt.to_period(\"M\")" in answer.code


def test_top_products_respects_n(analyst, sales):
    answer = analyst.ask("top 3 products by revenue")
    best = sales.groupby("product_name")["revenue"].sum().idxmax()
    assert len(answer.table) == 3 and answer.table.iloc[0, 0] == best


def test_count_question_gives_one_number(analyst, sales):
    answer = analyst.ask("How many customers do we have?")
    assert answer.table.iloc[0, 0] == sales["customer_id"].nunique()
    assert answer.chart.kind == "none"


def test_broken_code_gets_one_fix_attempt(sales):
    class BrokenFirst(DemoLLM):
        def complete(self, system, user):
            if "Result table" not in user and "Your code failed" not in user:
                return '{"code": "result = df[\\"nope\\"].sum()", "chart": "none"}'
            return super().complete(system, user)

    answer = Analyst(BrokenFirst(), sales).ask("total revenue")
    assert answer.attempts == 2 and answer.error is None


def test_unsafe_llm_code_is_never_run(sales):
    class Evil(DemoLLM):
        def complete(self, system, user):
            return '{"code": "import os\\nresult = os.listdir()", "chart": "none"}'

    answer = Analyst(Evil(), sales, max_fixes=1).ask("list files")
    assert answer.table is None and "Blocked" in answer.error and answer.insight == ""


# ---------- numbers check ----------
def test_numbers_check_flags_invented_numbers():
    table = pd.DataFrame({"region": ["South", "North"], "revenue": [600.0, 400.0]})
    assert check_numbers("South leads with 600.00, 60.0% of the total of 1,000.", table) == []
    assert check_numbers("South leads with 750 and grew 12.5%.", table) == ["750", "12.5%"]


def test_chart_choice_follows_the_shape_of_the_result():
    assert choose_chart(pd.DataFrame({"value": [3]})).kind == "none"
    assert choose_chart(pd.DataFrame({"month": ["2025-01", "2025-02"], "v": [1, 2]})).kind == "line"
    assert choose_chart(pd.DataFrame({"city": ["A", "B"], "v": [1, 2]})).kind == "bar"


# ---------- demo data + Power BI files ----------
def test_demo_data_is_1_to_2k_rows_and_consistent(sales):
    assert 1000 <= len(sales) <= 2000
    assert pd.api.types.is_datetime64_any_dtype(sales["order_date"])
    assert (sales["profit"] - (sales["revenue"] - sales["cost"])).abs().max() < 0.011
    assert "order_date (date)" in describe_schema(sales)


def test_star_schema_matches_flat_file(sales):
    data = REPO_ROOT / "powerbi" / "data"
    fact = pd.read_csv(data / "fact_sales.csv")
    assert len(fact) == len(sales)
    assert fact["revenue"].sum() == pytest.approx(sales["revenue"].sum())
    for dim, key in [("dim_product", "product_key"), ("dim_customer", "customer_key"),
                     ("dim_channel", "channel_key"), ("dim_date", "date_key")]:
        keys = pd.read_csv(data / f"{dim}.csv")[key]
        assert keys.is_unique and fact[key].isin(keys).all(), dim

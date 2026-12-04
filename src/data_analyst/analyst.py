"""The analyst: question -> pandas code (LLM) -> safe run -> table + chart -> insight (LLM) -> numbers check.

The LLM never does the maths. It writes code; the numbers come from running that code on the real data.
The insight is then checked: every number in it must be found in (or derived from) the result table.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from .llm import LLM, parse_json
from .prompts import CODE_SYSTEM, CODE_USER, FIX_USER, INSIGHT_SYSTEM, INSIGHT_USER
from .sandbox import run_code

TIME_WORDS = ("date", "month", "week", "year", "quarter", "day", "period")


def load_csv(source) -> pd.DataFrame:
    """Read a CSV and turn date-like columns (name contains 'date' or 'time') into real dates."""
    df = pd.read_csv(source)
    if df.empty:
        raise ValueError("The CSV has no rows.")
    for col in df.columns:
        is_text = not pd.api.types.is_numeric_dtype(df[col]) and not pd.api.types.is_datetime64_any_dtype(df[col])
        if is_text and any(w in str(col).lower() for w in ("date", "time")):
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().mean() > 0.9:
                df[col] = parsed
    return df


def describe_schema(df: pd.DataFrame) -> str:
    """Column names, types and example values: everything the LLM needs, without sending the whole file."""
    lines = []
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            lines.append(f"- {col} (date): from {s.min():%Y-%m-%d} to {s.max():%Y-%m-%d}")
        elif pd.api.types.is_numeric_dtype(s):
            lines.append(f"- {col} (number): min {s.min():g}, max {s.max():g}")
        else:
            examples = ", ".join(map(str, s.dropna().unique()[:4]))
            lines.append(f"- {col} (text, {s.nunique()} distinct): e.g. {examples}")
    return "\n".join(lines)


@dataclass
class Chart:
    kind: str  # bar | line | none
    x: str | None = None
    y: str | None = None


def choose_chart(table: pd.DataFrame, hint: str = "") -> Chart:
    """Pick a chart from the SHAPE of the result, using the LLM's hint only as a tie-breaker."""
    if table is None or len(table.columns) < 2 or len(table) < 2:
        return Chart("none")
    x = table.columns[0]
    numeric = [c for c in table.columns[1:] if pd.api.types.is_numeric_dtype(table[c])]
    if not numeric:
        return Chart("none")
    y = numeric[0]
    xs = table[x]
    looks_like_time = (pd.api.types.is_datetime64_any_dtype(xs) or any(w in str(x).lower() for w in TIME_WORDS)
                       or xs.astype(str).str.match(r"^\d{4}-\d{2}").all())
    if looks_like_time:
        return Chart("line", x, y)
    if len(table) <= 40 and hint != "line":
        return Chart("bar", x, y)
    return Chart("none")


NUMBER = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)(\s?%)?")
DATE_LIKE = re.compile(r"\b\d{4}-\d{2}(?:-\d{2})?\b")


def check_numbers(insight: str, table: pd.DataFrame, question: str = "") -> list[str]:
    """Return the numbers in the insight that can NOT be traced back to the result table."""
    values: list[float] = []
    texts = " ".join(map(str, table.to_numpy().ravel())) + " " + question + " " + " ".join(table.columns)
    allowed_text = {m.group(1).replace(",", "") for m in NUMBER.finditer(texts)}
    rows = table.head(60)
    shares: list[float] = []
    for col in rows.columns:
        if pd.api.types.is_numeric_dtype(rows[col]) and not pd.api.types.is_bool_dtype(rows[col]):
            col_vals = [float(v) for v in rows[col].dropna()]
            values += col_vals
            total = sum(col_vals)
            values.append(total)
            if col_vals:
                values.append(total / len(col_vals))
            if total:
                shares += [100 * v / total for v in col_vals]
            shares += [100 * (b - a) / a for a in col_vals for b in col_vals if a]
    unverified = []
    for m in NUMBER.finditer(DATE_LIKE.sub(" ", insight)):
        raw, pct = m.group(1).rstrip(","), m.group(2)
        clean = raw.replace(",", "")
        try:
            n = float(clean)
        except ValueError:
            continue
        if clean in allowed_text or (n.is_integer() and n <= 12) or n == len(table):
            continue
        decimals = len(clean.split(".")[1]) if "." in clean else 0
        tolerance = 0.5 * 10 ** -decimals + 1e-9
        pool = shares + values if pct else values
        if not any(abs(abs(c) - n) <= tolerance for c in pool):
            unverified.append(raw + ("%" if pct else ""))
    return unverified


@dataclass
class Answer:
    question: str
    code: str = ""
    table: pd.DataFrame | None = None
    chart: Chart = field(default_factory=lambda: Chart("none"))
    insight: str = ""
    unverified: list[str] = field(default_factory=list)
    error: str | None = None
    attempts: int = 0


def extract_plan(reply: str) -> tuple[str, str]:
    """Get (code, chart hint) from the LLM reply: JSON first, a ```python block as a fallback."""
    plan = parse_json(reply, {})
    if isinstance(plan, dict) and plan.get("code"):
        return str(plan["code"]).strip(), str(plan.get("chart", ""))
    block = re.search(r"```(?:python)?\s*(.*?)```", reply, re.DOTALL)
    return (block.group(1).strip() if block else reply.strip()), ""


class Analyst:
    def __init__(self, llm: LLM, df: pd.DataFrame, timeout_s: float = 15.0, max_fixes: int = 1):
        self.llm = llm
        self.df = df
        self.timeout_s = timeout_s
        self.max_fixes = max_fixes
        self.schema = describe_schema(df)

    def ask(self, question: str) -> Answer:
        answer = Answer(question)
        reply = self.llm.complete(CODE_SYSTEM, CODE_USER.format(rows=len(self.df), schema=self.schema,
                                                                question=question))
        code, hint = extract_plan(reply)
        for attempt in range(1, self.max_fixes + 2):
            answer.code, answer.attempts = code, attempt
            run = run_code(code, self.df, self.timeout_s)
            if run.error is None:
                answer.table, answer.error = run.table, None
                break
            answer.error = run.error
            if attempt > self.max_fixes:
                return answer
            reply = self.llm.complete(CODE_SYSTEM, FIX_USER.format(code=code, error=run.error, question=question))
            code, hint = extract_plan(reply)

        answer.chart = choose_chart(answer.table, hint)
        table_csv = answer.table.head(30).to_csv(index=False)
        answer.insight = self.llm.complete(INSIGHT_SYSTEM, INSIGHT_USER.format(question=question, table=table_csv))
        answer.unverified = check_numbers(answer.insight, answer.table, question)
        return answer

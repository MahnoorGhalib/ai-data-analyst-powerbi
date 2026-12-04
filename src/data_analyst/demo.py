"""Offline demo LLM: rule-based, so the whole app works with NO API key (tests, CI, demos).

For code, it matches words in the question to column names ("revenue by region" -> group by `region`,
sum `revenue`) and writes simple pandas code. For the insight, it reads the computed table and
describes the biggest/smallest values or the trend. It does not understand complex questions:
that is what Gemini or Ollama are for.
"""

from __future__ import annotations

import io
import re

import pandas as pd

PREFERRED_METRICS = ("revenue", "sales", "amount", "total", "profit", "price", "value")


def _fmt(v) -> str:
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.2f}"
    return f"{int(v):,}"


def _tokens(col: str) -> list[str]:
    return [t for t in re.split(r"[_\s]+", col.lower()) if t]


def _mentions(question_words: set[str], col: str) -> int:
    """How many parts of a column name appear in the question ('customer_segment' vs 'customer segments')."""
    hits = 0
    for t in _tokens(col):
        if t in {"id", "name"}:
            continue
        if t in question_words or t + "s" in question_words or t.rstrip("s") in question_words:
            hits += 1
    return hits


class DemoLLM:
    def complete(self, system: str, user: str) -> str:
        if "Result table" in user:
            return self._insight(user)
        if "Your code failed" in user:
            return '{"code": "result = df.describe().T.round(2)", "chart": "none"}'
        return self._code(user)

    # ---------- code ----------
    def _code(self, user: str) -> str:
        question = re.search(r"Question: (.*)", user).group(1).strip()
        q = question.lower()
        words = set(re.findall(r"[a-z]+", q))
        cols = re.findall(r"^- (.+?) \((number|date|text)", user, re.MULTILINE)
        nums = [c for c, k in cols if k == "number"]
        dates = [c for c, k in cols if k == "date"]
        texts = [c for c, k in cols if k == "text"]

        named = [c for c in nums if _mentions(words, c)]
        metric = (named[0] if named else next((c for p in PREFERRED_METRICS for c in nums if p in c.lower()), None)
                  or (nums[0] if nums else None))
        agg = "mean" if words & {"average", "mean", "avg"} else "sum"
        counting = bool(words & {"many", "count"}) or "number of" in q

        top = re.search(r"\b(?:top|best|bottom|worst)\s+(\d+)", q)
        n = int(top.group(1)) if top else 5
        wants_top = bool(top) or bool(words & {"top", "best", "biggest", "most", "highest", "lowest", "worst"})
        ascending = bool(words & {"lowest", "worst", "bottom", "least"})

        # 1) values over time
        period = next((p for w, p in (("month", "M"), ("monthly", "M"), ("trend", "M"), ("week", "W"),
                                      ("weekly", "W"), ("quarter", "Q"), ("quarterly", "Q"), ("year", "Y"),
                                      ("yearly", "Y"), ("annual", "Y"))
                       if w in words), None)
        if "over time" in q:
            period = period or "M"
        if dates and metric and period:
            label = {"M": "month", "W": "week", "Q": "quarter", "Y": "year"}[period]
            code = (f'result = (df.assign({label}=df["{dates[0]}"].dt.to_period("{period}").astype(str))\n'
                    f'          .groupby("{label}", as_index=False)["{metric}"].{agg}().round(2))')
            return self._reply(code, "line")

        # 2) average order value
        order_id = next((c for c in texts if _tokens(c)[:1] == ["order"] and "id" in _tokens(c)), None)
        if "order value" in q and order_id and metric:
            code = f'result = round(df.groupby("{order_id}")["{metric}"].sum().mean(), 2)'
            return self._reply(code, "none")

        # 3) group by a text column named in the question (words after "by"/"per"/"each" count most)
        by = re.search(r"\b(?:by|per|each|across)\b(.*)", q)
        by_words = set(re.findall(r"[a-z]+", by.group(1))) if by else set()
        scored = sorted(((_mentions(by_words, c) * 10 + _mentions(words, c), c.endswith("name"), c)
                         for c in texts if "id" not in _tokens(c)), reverse=True)
        group = scored[0][2] if scored and scored[0][0] else None
        id_cols = [c for c in texts if "id" in _tokens(c) and _mentions(words, c)]
        if counting and (not by_words or not group):  # "how many customers?" -> one number
            code = f'result = int(df["{id_cols[0]}"].nunique())' if id_cols else "result = len(df)"
            return self._reply(code, "none")
        if group and counting:
            counted = next((c for c in id_cols if c != group), None)
            label = _tokens(counted)[0] + "s" if counted else "rows"
            size = f'["{counted}"].nunique()' if counted else ".size()"
            code = (f'result = (df.groupby("{group}"){size}.reset_index(name="{label}")\n'
                    f'          .sort_values("{label}", ascending={ascending}))')
            return self._reply(code, "bar")
        if group and metric:
            code = (f'result = (df.groupby("{group}", as_index=False)["{metric}"].{agg}().round(2)\n'
                    f'          .sort_values("{metric}", ascending={ascending}))')
            if wants_top:
                code += f".head({n})"
            return self._reply(code, "bar")

        # 4) one number
        if metric and (words & {"total", "average", "mean", "avg", "overall"} or named):
            return self._reply(f'result = round(df["{metric}"].{agg}(), 2)', "none")
        if counting:
            return self._reply("result = len(df)", "none")
        return self._reply("result = df.describe().T.round(2)", "none")

    @staticmethod
    def _reply(code: str, chart: str) -> str:
        import json

        return json.dumps({"code": code, "chart": chart})

    # ---------- insight ----------
    def _insight(self, user: str) -> str:
        question = re.search(r"Question: (.*)", user).group(1).strip()
        table = pd.read_csv(io.StringIO(user.split("(computed by code, CSV):\n", 1)[1]))
        if table.shape == (1, 1):
            col, v = table.columns[0], table.iloc[0, 0]
            label = "answer" if col == "value" else col.replace("_", " ")
            return f"The {label} is {_fmt(v) if isinstance(v, (int, float)) else v}."
        numeric = [c for c in table.columns[1:] if pd.api.types.is_numeric_dtype(table[c])]
        if not numeric:
            return f"The result has {len(table)} rows. See the table for details."
        x, y = table.columns[0], numeric[0]
        metric = y.replace("_", " ")
        timeline = table[x].astype(str).str.match(r"^\d{4}").all()
        if timeline:
            first, last = table.iloc[0], table.iloc[-1]
            best = table.loc[table[y].idxmax()]
            text = f"{metric.capitalize()} went from {_fmt(first[y])} in {first[x]} to {_fmt(last[y])} in {last[x]}"
            if first[y]:
                change = 100 * (last[y] - first[y]) / first[y]
                text += f" ({'up' if change >= 0 else 'down'} {abs(change):.1f}%)"
            return text + f". The highest {metric} was {_fmt(best[y])} in {best[x]}."
        top, low = table.loc[table[y].idxmax()], table.loc[table[y].idxmin()]
        total = table[y].sum()
        text = f"{top[x]} leads with {_fmt(top[y])} {metric}"
        if total and (table[y] >= 0).all() and "average" not in question.lower():
            text += f", {100 * top[y] / total:.1f}% of the total in this table"
        return text + f". The lowest is {low[x]} with {_fmt(low[y])}."

"""Run LLM-written pandas code in a restricted way.

Two layers of protection:
1. A static check of the code's syntax tree (AST) BEFORE anything runs: only simple statements,
   no imports, no loops, no private/dunder names, and no pandas/numpy functions that read or
   write files (read_*, to_csv, ...), evaluate strings (eval, query) or touch the system.
2. The code then runs in a separate process with a tiny set of built-ins, a copy of the data,
   and a time limit. If it runs too long, the process is killed.

The code can only see three names: `df` (the data), `pd` and `np`. It must put its answer in `result`.
"""

from __future__ import annotations

import ast
import multiprocessing as mp
import queue
import time
from dataclasses import dataclass

import numpy as np
import pandas as pd


class UnsafeCodeError(ValueError):
    """The code uses something that is not allowed. Nothing was run."""


ALLOWED_NODES = (
    ast.Module, ast.Expr, ast.Assign, ast.AugAssign, ast.Name, ast.Load, ast.Store, ast.Attribute, ast.Call,
    ast.keyword, ast.Constant, ast.Subscript, ast.Slice, ast.Tuple, ast.List, ast.Dict, ast.Set, ast.Compare,
    ast.BoolOp, ast.BinOp, ast.UnaryOp, ast.IfExp, ast.Lambda, ast.arguments, ast.arg, ast.ListComp,
    ast.DictComp, ast.SetComp, ast.GeneratorExp, ast.comprehension, ast.Starred, ast.JoinedStr,
    ast.FormattedValue, ast.operator, ast.unaryop, ast.cmpop, ast.boolop,
)

# Attribute names that read/write files, evaluate strings or reach the system.
BLOCKED_ATTRS = {
    "eval", "query", "pipe", "style", "plot", "io", "api", "lib", "ctypeslib", "testing", "options",
    "set_option", "system", "load", "save", "savez", "savetxt", "loadtxt", "genfromtxt", "fromfile",
    "tofile", "memmap", "DataSource", "show_versions", "f2py", "os", "sys", "subprocess", "compat", "core",
    "util", "builtins", "shutil", "pathlib", "Path", "pickle", "format", "format_map", "distutils",
}
SAFE_TO_ATTRS = {"to_period", "to_timestamp", "to_frame", "to_numpy", "to_list", "to_dict", "to_datetime",
                 "to_numeric", "to_timedelta", "to_string"}

SAFE_BUILTINS = {
    name: __builtins__[name] if isinstance(__builtins__, dict) else getattr(__builtins__, name)
    for name in ("abs", "all", "any", "bool", "dict", "enumerate", "float", "int", "len", "list", "max", "min",
                 "range", "round", "set", "sorted", "str", "sum", "tuple", "zip", "True", "False", "None")
}


def check_code(code: str) -> ast.Module:
    """Raise UnsafeCodeError if the code is not allowed. Returns the parsed tree."""
    if len(code) > 4000:
        raise UnsafeCodeError("Code is too long (max 4000 characters).")
    try:
        tree = ast.parse(code)
    except SyntaxError as err:
        raise UnsafeCodeError(f"Syntax error: {err.msg} (line {err.lineno})") from err
    for node in ast.walk(tree):
        if not isinstance(node, ALLOWED_NODES):
            raise UnsafeCodeError(f"'{type(node).__name__}' is not allowed (only simple pandas statements).")
        if isinstance(node, ast.Name) and (node.id.startswith("_") or node.id not in SAFE_BUILTINS
                                           and node.id in dir(__import__("builtins"))):
            raise UnsafeCodeError(f"The name '{node.id}' is not allowed.")
        if isinstance(node, ast.Attribute):
            attr = node.attr
            blocked = (attr.startswith("_") or attr in BLOCKED_ATTRS or attr.startswith("read_")
                       or (attr.startswith("to_") and attr not in SAFE_TO_ATTRS))
            if blocked:
                raise UnsafeCodeError(f"'.{attr}' is not allowed (no file, network, system or string-eval access).")
    return tree


def _execute(code: str, df: pd.DataFrame):
    tree = check_code(code)
    scope = {"__builtins__": SAFE_BUILTINS, "pd": pd, "np": np, "df": df}
    body = tree.body
    last_value = None
    if body and isinstance(body[-1], ast.Expr):  # like a notebook: the last expression is the answer
        exec(compile(ast.Module(body=body[:-1], type_ignores=[]), "<analysis>", "exec"), scope)
        last_value = eval(compile(ast.Expression(body[-1].value), "<analysis>", "eval"), scope)
    else:
        exec(compile(tree, "<analysis>", "exec"), scope)
    if "result" in scope:
        return scope["result"]
    if last_value is not None:
        return last_value
    raise ValueError("The code did not set `result`.")


def _worker(code: str, df: pd.DataFrame, out) -> None:
    try:
        out.put(("ok", to_table(_execute(code, df))))
    except Exception as err:  # report every error back to the parent, never crash silently
        out.put(("error", f"{type(err).__name__}: {err}"))


@dataclass
class RunResult:
    table: pd.DataFrame | None
    error: str | None = None


def run_code(code: str, df: pd.DataFrame, timeout_s: float = 15.0) -> RunResult:
    """Check the code, then run it in a separate process with a time limit."""
    try:
        check_code(code)  # fail fast, before starting a process
    except UnsafeCodeError as err:
        return RunResult(None, f"Blocked: {err}")
    ctx = mp.get_context("spawn")  # same behaviour on Windows, macOS and Linux
    out = ctx.Queue()
    proc = ctx.Process(target=_worker, args=(code, df.copy(), out), daemon=True)
    proc.start()
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            status, payload = out.get(timeout=0.2)
            break
        except queue.Empty:
            if not proc.is_alive() and out.empty():  # crashed without sending a result
                return RunResult(None, f"The analysis process stopped unexpectedly (exit code {proc.exitcode}).")
            if time.monotonic() > deadline:
                proc.kill()
                proc.join()
                return RunResult(None, f"Stopped: the code ran longer than {timeout_s:g} seconds.")
    proc.join(timeout=5)
    if status == "ok":
        return RunResult(payload)
    return RunResult(None, payload)


def to_table(value) -> pd.DataFrame:
    """Turn whatever the code returned (number, Series, DataFrame) into a clean DataFrame."""
    if isinstance(value, pd.DataFrame):
        table = value
        named_index = isinstance(table.index, pd.MultiIndex) or table.index.name is not None
        table = table.reset_index(drop=not named_index)  # keep "region" from a groupby, drop a sorted 0..n
    elif isinstance(value, pd.Series):
        name = value.name if value.name is not None else "value"
        named_index = isinstance(value.index, pd.MultiIndex) or value.index.name is not None
        table = value.rename(name).reset_index(drop=not named_index)
        if not named_index:
            table = table.to_frame() if isinstance(table, pd.Series) else table
    elif isinstance(value, (int, float, np.integer, np.floating, str, bool, np.bool_)):
        table = pd.DataFrame({"value": [value]})
    elif isinstance(value, (list, tuple, dict)):
        table = pd.DataFrame(value) if isinstance(value, dict) else pd.DataFrame({"value": list(value)})
    else:
        raise TypeError(f"Unsupported result type: {type(value).__name__}")
    table = table.copy()
    table.columns = [str(c) for c in table.columns]
    for col in table.columns:  # Periods and dates are easier to read (and pickle) as text
        if isinstance(table[col].dtype, pd.PeriodDtype):
            table[col] = table[col].astype(str)
        elif pd.api.types.is_float_dtype(table[col]):
            table[col] = table[col].round(2)
    return table.head(500).reset_index(drop=True)

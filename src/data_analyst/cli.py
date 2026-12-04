"""Command line for the data analyst.

  data-analyst "revenue by region"                        demo sales data
  data-analyst "top 5 products by revenue" --csv my.csv   your own CSV
  data-analyst "monthly revenue" --provider demo          offline, no API key
"""

from __future__ import annotations

import argparse

from .analyst import Analyst, load_csv
from .config import Settings
from .llm import build_llm


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Ask a CSV a question in plain English")
    p.add_argument("question")
    p.add_argument("--csv", help="Path to a CSV file (default: the fictional demo sales data)")
    p.add_argument("--provider", choices=["gemini", "ollama", "demo"], help="Overrides LLM_PROVIDER")
    args = p.parse_args(argv)

    settings = Settings()
    if args.provider:
        settings.provider = args.provider
    df = load_csv(args.csv or settings.csv_path)
    answer = Analyst(build_llm(settings), df, settings.timeout_s).ask(args.question)

    print("--- Code (runs in the restricted sandbox) ---")
    print(answer.code)
    if answer.error:
        print(f"\nCould not answer: {answer.error}")
        raise SystemExit(1)
    print("\n--- Result ---")
    print(answer.table.head(20).to_string(index=False))
    if answer.chart.kind != "none":
        print(f"\nChart: {answer.chart.kind} of {answer.chart.y} by {answer.chart.x}")
    print("\n--- Insight ---")
    print(answer.insight)
    if answer.unverified:
        print(f"\nWarning: these numbers are not in the result table: {', '.join(answer.unverified)}")
    else:
        print("\nNumbers check: every number in the insight comes from the result table.")


if __name__ == "__main__":
    main()

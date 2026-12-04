"""Streamlit app: upload a CSV, ask a question, get the code, a table, a chart and a short insight.

Run: streamlit run app.py
"""

import streamlit as st

from data_analyst.analyst import Analyst, describe_schema, load_csv
from data_analyst.config import Settings
from data_analyst.llm import build_llm

st.set_page_config(page_title="AI Data Analyst", page_icon="📊", layout="wide")
settings = Settings()


@st.cache_data(show_spinner="Reading CSV...")
def read(data: bytes | None, path: str):
    import io

    return load_csv(io.BytesIO(data) if data is not None else path)


with st.sidebar:
    st.header("📁 Data")
    upload = st.file_uploader("Upload a CSV", type=["csv"])
    providers = ["gemini", "ollama", "demo"]
    provider = st.selectbox("LLM provider", providers,
                            index=providers.index(settings.provider) if settings.provider in providers else 0)
    st.caption("The AI writes pandas code. The code runs in a restricted sandbox: no files, no network, "
               "no imports, with a time limit. All numbers come from running the code.")

try:
    df = read(upload.getvalue() if upload else None, settings.csv_path)
except Exception as err:  # bad file: show the reason instead of a stack trace
    st.error(f"Could not read the CSV: {err}")
    st.stop()

with st.sidebar:
    st.markdown(f"**{upload.name if upload else 'Demo: Brightleaf Home & Garden sales (fictional)'}**")
    st.caption(f"{len(df):,} rows · {len(df.columns)} columns")
    with st.expander("Columns"):
        st.text(describe_schema(df))

settings.provider = provider
analyst = Analyst(build_llm(settings), df, settings.timeout_s)

st.title("📊 AI Data Analyst")
st.caption("Ask your data a question in plain English. You get a table, a chart and a short insight.")

examples = ["Revenue by region", "Monthly revenue trend", "Top 5 products by revenue", "Profit by category"]
cols = st.columns(len(examples))
# Draw every button first (a generator inside next() would stop at the clicked one and hide the rest).
pressed = [col.button(q, use_container_width=True) for col, q in zip(cols, examples, strict=True)]
clicked = next((q for q, was_pressed in zip(examples, pressed, strict=True) if was_pressed), None)
question = st.chat_input("e.g. Which channel brings the most orders?") or clicked

if question:
    st.subheader(question)
    with st.spinner("Writing and running the analysis..."):
        answer = analyst.ask(question)
    with st.expander("Code that produced these numbers", expanded=answer.error is not None):
        st.code(answer.code, language="python")
        if answer.attempts > 1:
            st.caption(f"The first code failed, so it was fixed automatically ({answer.attempts} attempts).")
    if answer.error:
        st.error(f"Could not answer this question: {answer.error}")
        st.stop()

    left, right = st.columns([3, 2])
    with left:
        chart = answer.chart
        data = answer.table.set_index(chart.x)[[chart.y]] if chart.kind != "none" else None
        if chart.kind == "line":
            st.line_chart(data)
        elif chart.kind == "bar":
            st.bar_chart(data, sort=False)  # keep the order of the result table (e.g. largest first)
        st.dataframe(answer.table, use_container_width=True, hide_index=True)
    with right:
        st.markdown("#### 💡 Insight")
        st.info(answer.insight)
        if answer.unverified:
            st.warning("Check these numbers, they are not in the result table: " + ", ".join(answer.unverified))
        else:
            st.success("Numbers check: every number in the insight comes from the result table.")
        st.download_button("Download result (CSV)", answer.table.to_csv(index=False), "result.csv", "text/csv")

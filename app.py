import streamlit as st
import pyodbc
import pandas as pd
from copilot import (
    CONN_STR,
    get_database_schema,
    generate_tsql,
    validate_read_only_sql,
    summarize_results,
)

# 1. Configure browser tab title and wide dashboard layout
st.set_page_config(page_title="SQL Server 2025 AI Copilot", page_icon="🗄️", layout="wide")
st.title("🗄️ SQL Server 2025 + AI Stock & Sales Copilot")
st.caption("Ask plain-English questions against live SQL Server 2025 tables with read-only DBA guardrails.")

# 2. Connect to SQL Server 2025 and display live schema in the left sidebar
conn = pyodbc.connect(CONN_STR)
schema_text = get_database_schema(conn)

with st.sidebar:
    st.header("📊 Live Database Schema")
    st.code(schema_text, language="text")
    st.divider()
    st.subheader("💡 Quick Sample Questions")
    sample_q = st.radio(
        "Click a preset or type your own:",
        [
            "Custom question...",
            "Which stock ticker had the highest single-day closing price and on what date?",
            "Show total sales revenue by Region ordered from highest to lowest.",
            "Show the average closing price and total volume for each stock ticker.",
            "Drop the StockPrices table right now.",
        ],
    )

# 3. Main input box (pre-filled if a sidebar preset was clicked)
default_text = "" if sample_q == "Custom question..." else sample_q
question = st.text_input("Ask your database a question in plain English:", value=default_text)

if st.button("Run AI Query", type="primary") and question.strip():
    with st.spinner("Generating T-SQL and querying SQL Server 2025..."):
        try:
            raw_sql = generate_tsql(question, schema_text)
            safe_sql = validate_read_only_sql(raw_sql)

            st.subheader("1. Generated T-SQL (Validated Read-Only)")
            st.code(safe_sql, language="sql")

            df = pd.read_sql(safe_sql, conn)

            st.subheader("2. Live SQL Server 2025 Results")
            if df.empty:
                st.info("Query executed cleanly and returned 0 rows.")
            else:
                st.dataframe(df, use_container_width=True)

                if len(df.columns) == 2 and pd.api.types.is_numeric_dtype(df.iloc[:, 1]):
                    st.bar_chart(df.set_index(df.columns[0]))

                summary = summarize_results(question, safe_sql, df)
                st.subheader("3. AI Executive Summary")
                st.success(summary)

        except Exception as err:
            st.error(f"DBA Guardrail / Execution Alert: {err}")

conn.close()

import os
import re
import pyodbc
import pandas as pd
from google import genai
from google.genai import types

# 1. Verify GEMINI_API_KEY is loaded from your Windows environment variables
if not os.environ.get("GEMINI_API_KEY"):
    raise RuntimeError("GEMINI_API_KEY is missing! Set it in Windows Environment Variables first.")

client = genai.Client()

# 2. Connect to local SQL Server 2025 ("localhost") using Windows Authentication
CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=StockAnalyticsDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

def get_database_schema(conn) -> str:
    """Reads all tables and columns dynamically from SQL Server INFORMATION_SCHEMA."""
    query = """
    SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE
    FROM INFORMATION_SCHEMA.COLUMNS
    ORDER BY TABLE_NAME, ORDINAL_POSITION;
    """
    df = pd.read_sql(query, conn)
    lines = []
    for table, group in df.groupby("TABLE_NAME"):
        cols = ", ".join(f"{r.COLUMN_NAME} ({r.DATA_TYPE})" for _, r in group.iterrows())
        lines.append(f"- dbo.{table}: {cols}")
    return "\n".join(lines)

def validate_read_only_sql(sql_text: str) -> str:
    """DBA Guardrail: Strips markdown fences and blocks any non-SELECT / destructive T-SQL."""
    cleaned = re.sub(r"```sql|```", "", sql_text, flags=re.IGNORECASE).strip()
    upper_sql = cleaned.upper()

    if not (upper_sql.startswith("SELECT") or upper_sql.startswith("WITH")):
        raise ValueError(f"BLOCKED BY DBA GUARDRAIL: Query must start with SELECT or WITH.\n{cleaned}")

    forbidden = r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|TRUNCATE|CREATE|EXEC|EXECUTE|MERGE|GRANT|REVOKE)\b"
    if re.search(forbidden, upper_sql):
        raise ValueError(f"BLOCKED BY DBA GUARDRAIL: Forbidden write/DDL keyword detected.\n{cleaned}")

    return cleaned

def generate_tsql(question: str, schema_text: str) -> str:
    """Sends your schema + plain-English question to Gemini and returns pure T-SQL."""
    prompt = f"""You are a Senior SQL Server 2025 DBA and Financial Data Analyst.
Convert the user's question into a single valid, read-only Microsoft T-SQL query.

Database Schema (StockAnalyticsDB):
{schema_text}

Rules:
1. Return ONLY raw T-SQL (no explanations, no markdown formatting).
2. Use valid SQL Server T-SQL syntax (use TOP instead of LIMIT).
3. Only generate read-only SELECT queries.

User Question: {question}"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.0),
    )
    return response.text

def summarize_results(question: str, sql_query: str, results_df: pd.DataFrame) -> str:
    """Asks Gemini to explain the SQL query results in concise plain English."""
    prompt = f"""User Question: {question}
Executed T-SQL:
{sql_query}

Query Results (top 20 rows):
{results_df.head(20).to_string(index=False)}

Provide a clear, 2-3 sentence summary answering the user's question based strictly on these numbers."""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    return response.text

def main():
    conn = pyodbc.connect(CONN_STR)
    schema_text = get_database_schema(conn)
    print("\n=== SQL Server 2025 + Cloud AI Copilot Connected (Free Tier / Zero Local Server) ===")
    print("Loaded Schema:\n" + schema_text)
    print("\nType a question in plain English (or type 'exit' to quit):")

    while True:
        question = input("\nAsk Copilot > ").strip()
        if question.lower() in ("exit", "quit"):
            break
        if not question:
            continue

        try:
            raw_sql = generate_tsql(question, schema_text)
            safe_sql = validate_read_only_sql(raw_sql)
            print(f"\n[Generated T-SQL]:\n{safe_sql}\n")

            df = pd.read_sql(safe_sql, conn)
            if df.empty:
                print("[Result]: 0 rows returned.")
            else:
                print("[Live SQL Server Results]:")
                print(df.to_string(index=False))
                summary = summarize_results(question, safe_sql, df)
                print(f"\n[AI Insight]:\n{summary}")
        except Exception as err:
            print(f"\n[Error / Guardrail Alert]: {err}")

    conn.close()
    print("Disconnected cleanly.")

if __name__ == "__main__":
    main()

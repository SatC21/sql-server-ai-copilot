import os
import json
import pyodbc
from google import genai
from google.genai import types

if not os.environ.get("GEMINI_API_KEY"):
    raise RuntimeError("GEMINI_API_KEY is missing! Set $env:GEMINI_API_KEY first.")

client = genai.Client()

CONN_STR = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=StockAnalyticsDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)

# 5 realistic SQL Server DBA Runbook entries
RUNBOOKS = [
    (
        "TempDB Allocation Contention",
        "When PAGELATCH_UP or PAGELATCH_EX waits spike on PFS, GAM, or SGAM pages (2:1:1, 2:1:2, 2:1:3), add multiple equal-sized TempDB data files (up to 8 files matching logical CPU cores) with identical initial size and autogrowth.",
    ),
    (
        "AlwaysOn Availability Group Synchronization Lag",
        "If secondary replica redo queue or log send queue grows rapidly, check network latency, verify endpoint encryption, inspect disk write latency on the secondary log drive, and temporarily switch heavy index rebuilds or batch loads to smaller chunks.",
    ),
    (
        "Transaction Log Full (Error 9002)",
        "When Error 9002 occurs in FULL recovery model, query sys.databases (log_reuse_wait_desc). If ACTIVE_BACKUP_OR_RESTORE or LOG_BACKUP appears, run an immediate BACKUP LOG to disk/URL; if ACTIVE_TRANSACTION appears, check DBCC OPENTRAN for long-running uncommitted sessions.",
    ),
    (
        "Parameter Sniffing Sudden CPU Spike",
        "When a stored procedure suddenly consumes high CPU and logical reads after a plan cache flush, compare actual vs. estimated rows in the execution plan, inspect Query Store for plan regressions, force the last known good plan, or add OPTION (RECOMPILE) for skewed parameters.",
    ),
    (
        "Deadlock Victim Resolution (Error 1205)",
        "To resolve recurring Error 1205 deadlocks, extract the xml_deadlock_report from the system_health Extended Events ring_buffer, ensure both transactions access tables in the exact same order, keep transactions short, and add covering indexes to eliminate key lookups.",
    ),
]

def get_embedding(text: str) -> list[float]:
    """Converts text into a 768-dimension numeric vector using Gemini embeddings."""
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return result.embeddings[0].values

def main():
    conn = pyodbc.connect(CONN_STR)
    cursor = conn.cursor()

    # 1. Create table using SQL Server 2025 native VECTOR(768) data type
    cursor.execute("""
    IF OBJECT_ID('dbo.DBARunbooks', 'U') IS NOT NULL DROP TABLE dbo.DBARunbooks;
    CREATE TABLE dbo.DBARunbooks (
        RunbookID INT IDENTITY(1,1) PRIMARY KEY,
        Title NVARCHAR(150) NOT NULL,
        Content NVARCHAR(MAX) NOT NULL,
        Embedding VECTOR(768) NOT NULL
    );
    """)
    conn.commit()
    print("Created dbo.DBARunbooks with native SQL Server 2025 VECTOR(768) column.")

    # 2. Generate embeddings and insert each runbook into SQL Server 2025
    for title, content in RUNBOOKS:
        vec = get_embedding(f"{title}: {content}")
        vec_json = json.dumps(vec)
        cursor.execute(
            "INSERT INTO dbo.DBARunbooks (Title, Content, Embedding) VALUES (?, ?, CAST(CAST(? AS VARCHAR(MAX)) AS VECTOR(768)));",
            (title, content, vec_json),
        )
        print(f"Inserted & embedded: {title}")

    conn.commit()
    cursor.close()
    conn.close()
    print("\nSuccess! All 5 DBA Runbooks stored with 768-dimension vectors in SQL Server 2025.")

if __name__ == "__main__":
    main()

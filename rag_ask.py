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

def get_embedding(text: str) -> list[float]:
    """Converts the user's question into a 768-dimension vector."""
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768),
    )
    return result.embeddings[0].values

def search_runbooks(conn, question_vec: list[float], top_k: int = 2):
    """Uses SQL Server 2025 VECTOR_DISTANCE('cosine') to retrieve closest runbooks."""
    vec_json = json.dumps(question_vec)
    sql = f"""
    SELECT TOP ({top_k})
        Title,
        Content,
        VECTOR_DISTANCE('cosine', Embedding, CAST(CAST(? AS VARCHAR(MAX)) AS VECTOR(768))) AS CosineDistance
    FROM dbo.DBARunbooks
    ORDER BY CosineDistance ASC;
    """
    cursor = conn.cursor()
    cursor.execute(sql, (vec_json,))
    rows = cursor.fetchall()
    cursor.close()
    return rows

def generate_grounded_answer(question: str, matches) -> str:
    """Generates a strictly grounded DBA answer using ONLY the retrieved runbooks."""
    context_blocks = []
    for idx, row in enumerate(matches, start=1):
        context_blocks.append(
            f"[Runbook {idx} | Distance: {row.CosineDistance:.4f}] {row.Title}:\n{row.Content}"
        )
    context_text = "\n\n".join(context_blocks)

    prompt = f"""You are a Senior SQL Server 2025 DBA Assistant.
Answer the user's question using ONLY the verified DBA Runbooks provided below.
If the runbooks do not contain the answer, say "I do not have a verified runbook for that issue."

Verified DBA Runbooks:
{context_text}

User Question: {question}"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.1),
    )
    return response.text

def main():
    conn = pyodbc.connect(CONN_STR)
    print("\n=== SQL Server 2025 Vector Search + RAG DBA Copilot ===")
    print("Ask a troubleshooting question (or type 'exit' to quit):")

    while True:
        question = input("\nDBA RAG > ").strip()
        if question.lower() in ("exit", "quit"):
            break
        if not question:
            continue

        # 1. Embed the user's question into a 768-dimension vector
        q_vec = get_embedding(question)

        # 2. Retrieve top 2 matching runbooks from SQL Server 2025 via Cosine Distance
        matches = search_runbooks(conn, q_vec, top_k=2)

        print("\n[Top SQL Server 2025 Vector Matches]:")
        for m in matches:
            print(f" - {m.Title} (Cosine Distance: {m.CosineDistance:.4f})")

        # 3. Generate grounded response
        answer = generate_grounded_answer(question, matches)
        print(f"\n[Grounded RAG Answer]:\n{answer}")

    conn.close()
    print("Disconnected cleanly.")

if __name__ == "__main__":
    main()

import pyodbc
import yfinance as yf
import pandas as pd

# 1. Connect to local SQL Server 2025 ("localhost") using Windows Authentication
conn_str = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=StockAnalyticsDB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)
conn = pyodbc.connect(conn_str)
cursor = conn.cursor()

# 2. Recreate dbo.StockPrices table in StockAnalyticsDB
cursor.execute("DROP TABLE IF EXISTS dbo.StockPrices;")
cursor.execute("""
CREATE TABLE dbo.StockPrices (
    Ticker VARCHAR(15) NOT NULL,
    TradeDate DATE NOT NULL,
    OpenPrice DECIMAL(12,2),
    HighPrice DECIMAL(12,2),
    LowPrice DECIMAL(12,2),
    ClosePrice DECIMAL(12,2),
    Volume BIGINT,
    CONSTRAINT PK_StockPrices PRIMARY KEY (Ticker, TradeDate)
);
""")
conn.commit()

# 3. Download 6 months of real US & Canadian stock prices via yfinance
tickers = ["AAPL", "MSFT", "NVDA", "TD.TO", "RY.TO"]
total_inserted = 0

for symbol in tickers:
    df = yf.download(symbol, period="6mo", interval="1d", progress=False).reset_index()
    df.columns = [col[0] if isinstance(col, tuple) else col for col in df.columns]
    rows = [
        (
            symbol,
            pd.to_datetime(r["Date"]).strftime("%Y-%m-%d"),
            round(float(r["Open"]), 2),
            round(float(r["High"]), 2),
            round(float(r["Low"]), 2),
            round(float(r["Close"]), 2),
            int(r["Volume"]),
        )
        for _, r in df.iterrows()
    ]
    cursor.executemany("INSERT INTO dbo.StockPrices VALUES (?, ?, ?, ?, ?, ?, ?);", rows)
    total_inserted += len(rows)

conn.commit()
conn.close()
print(f"Success! Loaded {total_inserted} real stock rows into SQL Server 2025 (StockAnalyticsDB.dbo.StockPrices).")

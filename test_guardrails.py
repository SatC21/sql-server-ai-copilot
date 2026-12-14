import os
import pytest

# Provide a dummy key so importing copilot.py succeeds inside GitHub Actions CI
os.environ.setdefault("GEMINI_API_KEY", "test-placeholder-key")

from copilot import validate_read_only_sql

def test_allows_valid_select():
    sql = "SELECT TOP 5 Ticker, ClosePrice FROM dbo.StockPrices ORDER BY ClosePrice DESC;"
    assert validate_read_only_sql(sql) == sql

def test_allows_valid_cte():
    sql = "WITH TopSales AS (SELECT Region, TotalAmount FROM dbo.SalesOrders) SELECT * FROM TopSales;"
    assert validate_read_only_sql(sql) == sql

def test_blocks_drop_table():
    with pytest.raises(ValueError, match="BLOCKED BY DBA GUARDRAIL"):
        validate_read_only_sql("DROP TABLE dbo.StockPrices;")

def test_blocks_delete_statement():
    with pytest.raises(ValueError, match="BLOCKED BY DBA GUARDRAIL"):
        validate_read_only_sql("DELETE FROM dbo.SalesOrders WHERE OrderID = 1;")

def test_blocks_update_statement():
    with pytest.raises(ValueError, match="BLOCKED BY DBA GUARDRAIL"):
        validate_read_only_sql("UPDATE dbo.SalesOrders SET TotalAmount = 0;")

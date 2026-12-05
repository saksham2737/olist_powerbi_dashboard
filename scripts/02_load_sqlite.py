"""
02_load_sqlite.py
Creates a SQLite data warehouse (olist_dw.db) from the clean CSVs and runs every query in
sql/02_analysis_queries.sql, printing the results.

Usage:
    python scripts/02_load_sqlite.py --clean data/clean --db olist_dw.db --sql sql
"""
import argparse
import re
import sqlite3
from pathlib import Path

import pandas as pd

LOAD_ORDER = ["dim_date", "dim_customer", "dim_product", "dim_seller", "fact_orders", "fact_sales"]


def main(clean: Path, db: Path, sql: Path):
    con = sqlite3.connect(db)
    con.executescript((sql / "01_create_star_schema.sql").read_text())
    for t in LOAD_ORDER:
        df = pd.read_csv(clean / f"{t}.csv")
        df.to_sql(t, con, if_exists="append", index=False)
        print(f"loaded {t:<13} {len(df):>8,} rows")

    # Each query in the analysis file starts with a line "-- Q<n>: title"
    text = (sql / "02_analysis_queries.sql").read_text()
    blocks = re.split(r"(?m)^-- Q(?=\d+:)", text)[1:]
    pd.set_option("display.width", 200, "display.max_columns", 20)
    for b in blocks:
        title = "Q" + b.splitlines()[0]
        print("\n" + "=" * 90 + "\n" + title + "\n" + "=" * 90)
        print(pd.read_sql_query("-- Q" + b, con).to_string(index=False))
    con.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clean", type=Path, default=Path("data/clean"))
    ap.add_argument("--db", type=Path, default=Path("olist_dw.db"))
    ap.add_argument("--sql", type=Path, default=Path("sql"))
    a = ap.parse_args()
    main(a.clean, a.db, a.sql)

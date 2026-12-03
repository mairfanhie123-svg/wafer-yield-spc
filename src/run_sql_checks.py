import sqlite3
from pathlib import Path
import pandas as pd


def run_yield_queries(db_path: Path, sql_file_path: Path, output_dir: Path) -> None:
    """Reads SQL queries from file, executes them against SQLite, and saves reports."""
    db_path = Path(db_path)
    sql_file_path = Path(sql_file_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")
    if not sql_file_path.is_file():
        raise FileNotFoundError(f"SQL file not found: {sql_file_path}")

    with sql_file_path.open("r", encoding="utf-8") as f:
        raw_sql = f.read()

    # Split individual queries by semicolon
    queries = [q.strip() for q in raw_sql.split(";") if q.strip()]

    with sqlite3.connect(db_path) as conn:
        for idx, query in enumerate(queries, start=1):
            print(f"\n--- Running SQL Query {idx} ---")
            df_result = pd.read_sql_query(query, conn)
            print(df_result.head(5))

            if idx == 3:
                out_file = output_dir / "top_yield_drops_sql.csv"
                df_result.to_csv(out_file, index=False)
                print(f"Saved Day-over-Day Yield Drops to: {out_file}")


if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    DB_PATH = PROJECT_ROOT / "data" / "fab_yield.db"
    SQL_PATH = PROJECT_ROOT / "sql" / "yield_analysis.sql"
    OUT_DIR = PROJECT_ROOT / "outputs"

    run_yield_queries(DB_PATH, SQL_PATH, OUT_DIR)

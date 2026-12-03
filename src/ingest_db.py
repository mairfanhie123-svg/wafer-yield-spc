import os
import sqlite3
import pandas as pd


def load_and_clean_raw_data(csv_path: str) -> pd.DataFrame:
    """Loads raw SECOM CSV, standardizes column names, and parses timestamps."""
    df = pd.read_csv(csv_path)

    # 1. Create a clean 1-indexed primary key for each wafer run
    df.insert(0, "wafer_id", range(1, len(df) + 1))

    # 2. Standardize timestamp column to ISO format string for SQLite compatibility
    df["timestamp"] = pd.to_datetime(df["Time"]).dt.strftime("%Y-%m-%d %H:%M:%S")
    df = df.drop(columns=["Time"])

    # 3. Convert Pass/Fail (-1 = Pass, 1 = Fail) to binary is_fail (0 = Pass, 1 = Fail)
    df["is_fail"] = df["Pass/Fail"].map({-1: 0, 1: 1})
    df = df.drop(columns=["Pass/Fail"])

    # 4. Rename numeric sensor columns ('0'..'589') to ('sensor_0'..'sensor_589')
    # so SQL queries don't require double-quotes around numbers
    sensor_rename_map = {
        str(i): f"sensor_{i}" for i in range(590) if str(i) in df.columns
    }
    df = df.rename(columns=sensor_rename_map)

    return df


def build_sqlite_database(df: pd.DataFrame, db_path: str) -> None:
    """Splits flat wafer telemetry into 3 normalized SQLite tables."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    # Split into 3 logical fab tables
    wafers_df = df[["wafer_id", "timestamp"]].copy()
    test_results_df = df[["wafer_id", "is_fail"]].copy()

    sensor_cols = ["wafer_id"] + [
        col for col in df.columns if col.startswith("sensor_")
    ]
    sensor_readings_df = df[sensor_cols].copy()

    # Write tables to SQLite and create indexes on primary keys for fast JOINs
    with sqlite3.connect(db_path) as conn:
        wafers_df.to_sql("wafers", conn, if_exists="replace", index=False)
        test_results_df.to_sql("test_results", conn, if_exists="replace", index=False)
        sensor_readings_df.to_sql("sensor_readings", conn, if_exists="replace", index=False)

        conn.execute("CREATE INDEX IF NOT EXISTS idx_wafers_id ON wafers(wafer_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_results_id ON test_results(wafer_id);")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sensors_id ON sensor_readings(wafer_id);")

    print(f"Success! Database saved to: {db_path}")
    print(f" -> wafers table: {wafers_df.shape}")
    print(f" -> test_results table: {test_results_df.shape}")
    print(f" -> sensor_readings table: {sensor_readings_df.shape}")


from pathlib import Path

if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    RAW_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "uci-secom.csv"
    DB_OUTPUT_PATH = PROJECT_ROOT / "data" / "fab_yield.db"

    cleaned_df = load_and_clean_raw_data(str(RAW_CSV_PATH))
    build_sqlite_database(cleaned_df, str(DB_OUTPUT_PATH))

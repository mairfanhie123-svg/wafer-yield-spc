import os
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd
from typing import Tuple


def load_joined_data_from_db(db_path: Path) -> pd.DataFrame:
    """Pulls joined wafer metadata, test results, and sensor readings from SQLite."""
    query = """
    SELECT 
        w.wafer_id,
        w.timestamp,
        t.is_fail,
        s.*
    FROM wafers w
    INNER JOIN test_results t ON w.wafer_id = t.wafer_id
    INNER JOIN sensor_readings s ON w.wafer_id = s.wafer_id
    ORDER BY w.wafer_id;
    """
    db_path = Path(db_path)
    if not db_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    with sqlite3.connect(db_path) as conn:
        df = pd.read_sql_query(query, conn)

    # Remove duplicate wafer_id column created by s.*
    df = df.loc[:, ~df.columns.duplicated()]
    return df


def audit_and_clean_sensors(
    df: pd.DataFrame, max_missing_pct: float = 50.0
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Audits all 590 sensors for missingness and zero variance.
    Drops defective sensors and median-imputes remaining valid sensors.
    """
    meta_cols = ["wafer_id", "timestamp", "is_fail"]
    missing_meta = [col for col in meta_cols if col not in df.columns]
    if missing_meta:
        raise ValueError(f"Missing required columns: {missing_meta}")

    sensor_cols = [c for c in df.columns if c.startswith("sensor_")]
    if sensor_cols:
        df = df.copy()
        df[sensor_cols] = df[sensor_cols].replace([np.inf, -np.inf], np.nan)

    audit_records = []
    valid_sensors = []

    for col in sensor_cols:
        missing_pct = round(df[col].isna().mean() * 100, 2)
        std_val = df[col].std(skipna=True)

        if missing_pct > max_missing_pct:
            status = "DROPPED_HIGH_MISSING"
        elif pd.isna(std_val) or std_val == 0:
            status = "DROPPED_ZERO_VARIANCE"
        else:
            status = "KEPT"
            valid_sensors.append(col)

        audit_records.append(
            {
                "sensor_name": col,
                "missing_pct": missing_pct,
                "std_dev": round(std_val, 6) if pd.notna(std_val) else 0.0,
                "status": status,
            }
        )

    audit_df = pd.DataFrame(audit_records)

    # Keep metadata + valid sensors, then fill minor gaps with column median
    cleaned_df = df[meta_cols + valid_sensors].copy()
    cleaned_df[valid_sensors] = cleaned_df[valid_sensors].fillna(
        cleaned_df[valid_sensors].median()
    )

    return cleaned_df, audit_df


if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    DB_PATH = PROJECT_ROOT / "data" / "fab_yield.db"
    CLEAN_CSV_PATH = PROJECT_ROOT / "data" / "cleaned_wafer_telemetry.csv"
    AUDIT_CSV_PATH = PROJECT_ROOT / "outputs" / "sensor_audit.csv"

    os.makedirs(AUDIT_CSV_PATH.parent, exist_ok=True)

    raw_joined_df = load_joined_data_from_db(DB_PATH)
    cleaned_df, audit_df = audit_and_clean_sensors(raw_joined_df, max_missing_pct=50.0)

    cleaned_df.to_csv(CLEAN_CSV_PATH, index=False)
    audit_df.to_csv(AUDIT_CSV_PATH, index=False)

    print("Sensor Audit Summary:")
    print(audit_df["status"].value_counts())
    print(f"\nCleaned dataset shape: {cleaned_df.shape}")
    print(f"Saved audit report to: {AUDIT_CSV_PATH}")

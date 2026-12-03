import sqlite3
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.clean_audit import audit_and_clean_sensors
from src.spc_analysis import run_spc_and_hypothesis_tests


DB_PATH = PROJECT_ROOT / "data" / "fab_yield.db"


def test_database_tables_and_row_counts():
    """Verifies SQLite database exists and all 3 normalized tables have 1,567 wafers."""
    assert DB_PATH.exists(), f"Database not found at {DB_PATH}"

    with sqlite3.connect(DB_PATH) as conn:
        for table in ["wafers", "test_results", "sensor_readings"]:
            count = conn.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
            assert count == 1567, f"Expected 1567 rows in {table}, got {count}"


def test_no_duplicate_wafer_ids():
    """Ensures primary key integrity across wafers and test_results tables."""
    with sqlite3.connect(DB_PATH) as conn:
        unique_wafers = conn.execute(
            "SELECT COUNT(DISTINCT wafer_id) FROM wafers;"
        ).fetchone()[0]
        assert unique_wafers == 1567


def test_audit_drops_dead_and_high_missing_sensors():
    """Tests that zero-variance and >50% missing sensors are quarantined properly."""
    synthetic_df = pd.DataFrame(
        {
            "wafer_id": range(1, 5),
            "timestamp": ["2026-01-01 00:00:00"] * 4,
            "is_fail": [0, 0, 1, 1],
            "sensor_good": [10.0, 10.5, 15.2, 10.1],
            "sensor_dead": [5.0, 5.0, 5.0, 5.0],          # Zero variance
            "sensor_missing": [1.0, np.nan, np.nan, np.nan],  # 75% missing
        }
    )

    cleaned_df, audit_df = audit_and_clean_sensors(synthetic_df, max_missing_pct=50.0)

    assert "sensor_good" in cleaned_df.columns
    assert "sensor_dead" not in cleaned_df.columns
    assert "sensor_missing" not in cleaned_df.columns
    assert cleaned_df.isna().sum().sum() == 0

    status_map = dict(zip(audit_df["sensor_name"], audit_df["status"]))
    assert status_map["sensor_dead"] == "DROPPED_ZERO_VARIANCE"
    assert status_map["sensor_missing"] == "DROPPED_HIGH_MISSING"


def test_spc_detects_known_shifted_sensor():
    """Verifies Mann-Whitney U and 3-sigma logic catch an obvious sensor excursion."""
    rng = np.random.default_rng(42)
    pass_readings = rng.normal(loc=50.0, scale=1.0, size=100)
    fail_readings = rng.normal(loc=65.0, scale=1.0, size=20)  # +15 sigma shift

    synthetic_df = pd.DataFrame(
        {
            "wafer_id": range(1, 121),
            "timestamp": ["2026-01-01 00:00:00"] * 120,
            "is_fail": [0] * 100 + [1] * 20,
            "sensor_0": np.concatenate([pass_readings, fail_readings]),
        }
    )

    results = run_spc_and_hypothesis_tests(synthetic_df, alpha=0.05)
    top_row = results.iloc[0]

    assert top_row["sensor_name"] == "sensor_0"
    assert top_row["p_value"] < 1e-8
    assert bool(top_row["bonferroni_significant"]) is True
    assert top_row["fail_ooc_pct"] == 100.0

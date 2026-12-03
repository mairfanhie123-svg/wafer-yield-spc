import os
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.stats import mannwhitneyu


def run_spc_and_hypothesis_tests(
    df: pd.DataFrame, alpha: float = 0.05
) -> pd.DataFrame:
    """
    Runs Mann-Whitney U tests and +/- 3-sigma SPC excursion analysis
    across all valid sensors comparing passing vs. failing wafers.
    """
    sensor_cols = [c for c in df.columns if c.startswith("sensor_")]
    if not sensor_cols:
        return pd.DataFrame(
            columns=[
                "sensor_name", "p_value", "bonferroni_significant",
                "pass_median", "fail_median", "median_shift",
                "ucl_3sigma", "lcl_3sigma", "pass_ooc_pct", "fail_ooc_pct",
            ]
        )

    pass_df = df[df["is_fail"] == 0]
    fail_df = df[df["is_fail"] == 1]
    if pass_df.empty or fail_df.empty:
        raise ValueError("SPC analysis requires both passing and failing wafers")

    bonferroni_alpha = alpha / len(sensor_cols)
    results = []

    for col in sensor_cols:
        pass_vals = pass_df[col].to_numpy(dtype=float)
        fail_vals = fail_df[col].to_numpy(dtype=float)
        pass_vals = pass_vals[np.isfinite(pass_vals)]
        fail_vals = fail_vals[np.isfinite(fail_vals)]
        if pass_vals.size == 0 or fail_vals.size == 0:
            raise ValueError(f"Sensor {col} has no finite values in both groups")

        # 1. Non-parametric Mann-Whitney U test (robust to skewed fab telemetry)
        u_stat, p_val = mannwhitneyu(pass_vals, fail_vals, alternative="two-sided")

        # 2. Baseline +/- 3-sigma SPC limits derived from healthy (passing) wafers
        mean_pass = np.mean(pass_vals)
        std_pass = np.std(pass_vals, ddof=1)
        ucl = mean_pass + 3 * std_pass
        lcl = mean_pass - 3 * std_pass

        # 3. Calculate % of failing wafers that breach +/- 3-sigma control limits
        fail_out_of_spec_pct = np.mean((fail_vals > ucl) | (fail_vals < lcl)) * 100
        pass_out_of_spec_pct = np.mean((pass_vals > ucl) | (pass_vals < lcl)) * 100

        # 4. Median shift magnitude
        median_diff = np.median(fail_vals) - np.median(pass_vals)

        results.append(
            {
                "sensor_name": col,
                "p_value": p_val,
                "bonferroni_significant": p_val < bonferroni_alpha,
                "pass_median": round(float(np.median(pass_vals)), 4),
                "fail_median": round(float(np.median(fail_vals)), 4),
                "median_shift": round(float(median_diff), 4),
                "ucl_3sigma": round(float(ucl), 4),
                "lcl_3sigma": round(float(lcl), 4),
                "pass_ooc_pct": round(float(pass_out_of_spec_pct), 2),
                "fail_ooc_pct": round(float(fail_out_of_spec_pct), 2),
            }
        )

    results_df = pd.DataFrame(results).sort_values("p_value", ascending=True)
    return results_df


def plot_top_culprit_spc_chart(
    df: pd.DataFrame, top_sensor_row: pd.Series, output_path: Path
) -> None:
    """Generates a +/- 3-sigma SPC control chart for the #1 ranked culprit sensor."""
    sensor = top_sensor_row["sensor_name"]
    ucl = top_sensor_row["ucl_3sigma"]
    lcl = top_sensor_row["lcl_3sigma"]
    mean_val = (ucl + lcl) / 2.0

    pass_wafers = df[df["is_fail"] == 0]
    fail_wafers = df[df["is_fail"] == 1]

    plt.figure(figsize=(12, 5))
    plt.scatter(
        pass_wafers["wafer_id"],
        pass_wafers[sensor],
        color="#2b7bba",
        alpha=0.55,
        s=18,
        label="Pass Wafer (is_fail=0)",
    )
    plt.scatter(
        fail_wafers["wafer_id"],
        fail_wafers[sensor],
        color="#d9383a",
        alpha=0.9,
        s=36,
        marker="x",
        label="Fail Wafer (is_fail=1)",
    )

    plt.axhline(mean_val, color="green", linestyle="-", linewidth=1.2, label="Baseline Mean (μ)")
    plt.axhline(ucl, color="orange", linestyle="--", linewidth=1.5, label=f"UCL (+3σ = {ucl})")
    plt.axhline(lcl, color="orange", linestyle="--", linewidth=1.5, label=f"LCL (-3σ = {lcl})")

    plt.title(f"SPC Control Chart: {sensor} (p-value = {top_sensor_row['p_value']:.2e})")
    plt.xlabel("Chronological Wafer Run ID")
    plt.ylabel(f"{sensor} Reading")
    plt.legend(loc="upper right")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()


if __name__ == "__main__":
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    CLEAN_CSV_PATH = PROJECT_ROOT / "data" / "cleaned_wafer_telemetry.csv"
    OUT_DIR = PROJECT_ROOT / "outputs"
    os.makedirs(OUT_DIR, exist_ok=True)

    df = pd.read_csv(CLEAN_CSV_PATH)
    spc_results = run_spc_and_hypothesis_tests(df, alpha=0.05)

    top_15_path = OUT_DIR / "top_15_culprit_sensors.csv"
    spc_results.head(15).to_csv(top_15_path, index=False)

    sig_count = spc_results["bonferroni_significant"].sum()
    print(f"Total sensors passing Bonferroni significance (alpha=0.05): {sig_count}")
    print("\nTop 10 Root-Cause Culprit Sensors:")
    print(
        spc_results[
            ["sensor_name", "p_value", "pass_median", "fail_median", "fail_ooc_pct"]
        ].head(10)
    )

    # Plot SPC chart for #1 culprit sensor
    top_sensor = spc_results.iloc[0]
    chart_path = OUT_DIR / f"spc_chart_{top_sensor['sensor_name']}.png"
    plot_top_culprit_spc_chart(df, top_sensor, chart_path)
    print(f"\nSaved SPC control chart to: {chart_path}")

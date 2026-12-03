# Wafer Yield SPC

A Python and SQLite project for analyzing semiconductor wafer yield using the UCI SECOM dataset. It cleans and audits 590 sensor channels, ingests wafer telemetry into a normalized SQLite database, calculates yield trends with SQL, and identifies likely sensor-related root causes using Statistical Process Control (SPC) and hypothesis testing.

## Key Features

- Normalizes raw UCI SECOM telemetry into wafer, test-result, and sensor-reading tables
- Audits sensors for missing values and zero variance
- Removes unusable sensor channels and median-imputes valid channels
- Calculates overall, daily, day-over-day, and rolling yield metrics
- Runs Mann–Whitney U tests comparing passing and failing wafers
- Applies Bonferroni correction for multiple sensor comparisons
- Builds ±3-sigma control limits from passing-wafer readings
- Produces CSV reports and an SPC control chart for the top culprit sensor
- Includes pytest coverage for database integrity and core analysis logic

## Data

The project uses the [UCI SECOM dataset](https://archive.ics.uci.edu/dataset/179/secom). The raw data contains 1,567 wafers and 590 numeric sensor channels.

```text
data/
├── raw/uci-secom.csv                 # Original SECOM telemetry
├── fab_yield.db                      # Normalized SQLite database
└── cleaned_wafer_telemetry.csv       # Audited, cleaned wafer-level dataset
```

The source label mapping is:

| Source value | `is_fail` value | Meaning |
|---|---:|---|
| `-1` | `0` | Pass |
| `1` | `1` | Fail |

## Project Structure

```text
.
├── data/
│   ├── raw/
│   ├── fab_yield.db
│   └── cleaned_wafer_telemetry.csv
├── outputs/
│   ├── sensor_audit.csv
│   ├── top_15_culprit_sensors.csv
│   ├── top_yield_drops_sql.csv
│   └── spc_chart_sensor_59.png
├── sql/
│   └── yield_analysis.sql
├── src/
│   ├── ingest_db.py
│   ├── clean_audit.py
│   ├── run_sql_checks.py
│   └── spc_analysis.py
├── tests/
│   └── test_pipeline.py
├── uci-secom.csv
└── requirements.txt
```

## Requirements

- Python 3.9 or newer
- The dependencies listed in `requirements.txt`

## Installation

Clone the repository and install the Python dependencies:

```bash
git clone https://github.com/mairfanhie123-svg/wafer-yield-spc.git
cd wafer-yield-spc
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
```

## Running the Pipeline

Run the stages in the following order:

```bash
# 1. Normalize the raw CSV into SQLite tables
python src/ingest_db.py

# 2. Audit and clean sensor channels
python src/clean_audit.py

# 3. Run yield and trend queries
python src/run_sql_checks.py

# 4. Run SPC and sensor significance analysis
python src/spc_analysis.py
```

## SQLite Schema

`data/fab_yield.db` contains three normalized tables:

- `wafers`: wafer ID and timestamp
- `test_results`: wafer ID and pass/fail status
- `sensor_readings`: wafer ID and 590 sensor channels

Each table is keyed by `wafer_id`, with unique indexes for efficient joins.

## SQL Analysis

[`sql/yield_analysis.sql`](sql/yield_analysis.sql) contains queries for:

1. Overall fab yield
2. Daily yield and low-yield excursion alerts
3. Day-over-day yield drops
4. Rolling 20-wafer yield
5. Mean sensor readings for passing versus failing wafers

The final day-over-day yield-drop report is saved to:

```text
outputs/top_yield_drops_sql.csv
```

## Sensor Cleaning

The cleaning stage audits every column that begins with `sensor_`:

- Sensors with more than 50% missing values are dropped
- Zero-variance sensors are dropped
- Remaining missing values are median-imputed
- Infinite values are converted to missing values before auditing

The resulting audit is written to:

```text
outputs/sensor_audit.csv
```

## SPC and Hypothesis Testing

For each valid sensor, the analysis:

1. Compares passing and failing wafer readings with a two-sided Mann–Whitney U test
2. Applies a Bonferroni threshold: `0.05 / number_of_valid_sensors`
3. Computes the median shift from passing to failing wafers
4. Calculates passing-wafer mean ± 3 standard deviations
5. Measures the percentage of passing and failing wafers outside those control limits

The top 15 ranked sensors are written to:

```text
outputs/top_15_culprit_sensors.csv
```

An SPC chart for the highest-ranked culprit sensor is saved to:

```text
outputs/spc_chart_sensor_59.png
```

## Testing

Run the test suite with:

```bash
pytest -q
```

The tests verify:

- Database table existence and row counts
- Unique wafer IDs
- Zero-variance and high-missingness sensor removal
- Median imputation behavior
- Detection of an intentionally shifted sensor

## Example Sensor Findings

The existing generated report ranks `sensor_59` highest by p-value. It also demonstrates that some sensors are statistically significant after Bonferroni correction, while the SPC breach rate may differ substantially between passing and failing wafers.

These findings are analytical signals rather than conclusive evidence of a physical manufacturing fault. SPC limits and hypothesis tests should be validated against process knowledge and additional production data.

## Rebuilding Outputs

After changing source data or analysis parameters, rerun the pipeline from the repository root:

```bash
python src/ingest_db.py
python src/clean_audit.py
python src/run_sql_checks.py
python src/spc_analysis.py
pytest -q
```

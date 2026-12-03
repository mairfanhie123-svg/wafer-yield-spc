-- ============================================================================
-- 1. OVERALL BASELINE FAB YIELD
-- ============================================================================
SELECT 
    COUNT(w.wafer_id) AS total_wafers,
    SUM(CASE WHEN t.is_fail = 0 THEN 1 ELSE 0 END) AS passed_wafers,
    SUM(t.is_fail) AS failed_wafers,
    ROUND(100.0 * SUM(1 - t.is_fail) / COUNT(w.wafer_id), 2) AS overall_yield_pct
FROM wafers w
INNER JOIN test_results t ON w.wafer_id = t.wafer_id;


-- ============================================================================
-- 2. DAILY YIELD TREND & LOW-YIELD EXCURSION ALERTS (< 90% YIELD)
-- ============================================================================
SELECT 
    DATE(w.timestamp) AS run_date,
    COUNT(w.wafer_id) AS wafers_tested,
    SUM(t.is_fail) AS failed_wafers,
    ROUND(100.0 * SUM(1 - t.is_fail) / COUNT(w.wafer_id), 2) AS daily_yield_pct,
    CASE 
        WHEN (100.0 * SUM(1 - t.is_fail) / COUNT(w.wafer_id)) < 90.0 THEN 'EXCURSION ALERT'
        ELSE 'NORMAL'
    END AS fab_status
FROM wafers w
INNER JOIN test_results t ON w.wafer_id = t.wafer_id
GROUP BY DATE(w.timestamp)
HAVING COUNT(w.wafer_id) >= 5
ORDER BY run_date;


-- ============================================================================
-- 3. DAY-OVER-DAY YIELD DROP DETECTION (CTE + LAG WINDOW FUNCTION)
-- ============================================================================
WITH daily_yield AS (
    SELECT 
        DATE(w.timestamp) AS run_date,
        COUNT(w.wafer_id) AS wafers_tested,
        100.0 * SUM(1 - t.is_fail) / COUNT(w.wafer_id) AS yield_pct
    FROM wafers w
    INNER JOIN test_results t ON w.wafer_id = t.wafer_id
    GROUP BY DATE(w.timestamp)
    HAVING COUNT(w.wafer_id) >= 5
),
yield_with_lag AS (
    SELECT
        run_date,
        wafers_tested,
        ROUND(yield_pct, 2) AS yield_pct,
        ROUND(LAG(yield_pct) OVER (ORDER BY run_date), 2) AS prev_day_yield_pct,
        yield_pct AS yield_exact,
        LAG(yield_pct) OVER (ORDER BY run_date) AS prev_day_yield_exact
    FROM daily_yield
)
SELECT 
    run_date,
    wafers_tested,
    yield_pct,
    prev_day_yield_pct,
    ROUND(yield_exact - prev_day_yield_exact, 2) AS yield_change_pct
FROM yield_with_lag
ORDER BY yield_change_pct ASC
LIMIT 10;


-- ============================================================================
-- 4. ROLLING 20-WAFER MOVING AVERAGE YIELD (SLIDING WINDOW)
-- ============================================================================
SELECT 
    w.wafer_id,
    w.timestamp,
    t.is_fail,
    ROUND(
        AVG(100.0 * (1 - t.is_fail)) OVER (
            ORDER BY w.timestamp, w.wafer_id 
            ROWS BETWEEN 19 PRECEDING AND CURRENT ROW
        ), 2
    ) AS rolling_20_wafer_yield_pct
FROM wafers w
INNER JOIN test_results t ON w.wafer_id = t.wafer_id
ORDER BY w.wafer_id;


-- ============================================================================
-- 5. THREE-TABLE JOIN: SENSOR MEAN COMPARISON (PASS VS FAIL)
-- ============================================================================
SELECT 
    t.is_fail,
    COUNT(*) AS wafer_count,
    ROUND(AVG(s.sensor_0), 3) AS avg_sensor_0,
    ROUND(AVG(s.sensor_1), 3) AS avg_sensor_1,
    ROUND(AVG(s.sensor_59), 3) AS avg_sensor_59
FROM wafers w
INNER JOIN test_results t ON w.wafer_id = t.wafer_id
INNER JOIN sensor_readings s ON w.wafer_id = s.wafer_id
GROUP BY t.is_fail;

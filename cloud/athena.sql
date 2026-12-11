-- Select the stack's Athena workgroup and database first.
-- Run after each Glue job to register new partitions.
MSCK REPAIR TABLE curated_telemetry;

-- Hourly historical measurements and decisions.
SELECT date_trunc('hour', event_time) AS hour,
       avg(temperature_c) AS avg_temp_c,
       avg(soil_moisture_pct) AS avg_soil_pct,
       sum(pump_seconds) AS pump_seconds,
       sum(fan_seconds) AS fan_seconds
FROM curated_telemetry
GROUP BY 1
ORDER BY 1;

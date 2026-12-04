from math import isclose, isfinite


def _at_least(value: float, threshold: float) -> bool:
    return value > threshold or isclose(value, threshold, rel_tol=0, abs_tol=1e-9)


def _below(value: float, threshold: float) -> bool:
    return value < threshold and not isclose(value, threshold, rel_tol=0, abs_tol=1e-9)


def decide(
    soil_moisture_pct: float,
    temperature_c: float,
    last_pump_at: float | None,
    now: float,
    pump_cooldown_s: float = 60,
    critical_soil_pct: float = 25,
    low_soil_pct: float = 50,
    fan_on_temperature_c: float = 24,
    fan_hot_temperature_c: float = 28,
) -> dict[str, int | str]:
    if not isfinite(soil_moisture_pct) or not 0 <= soil_moisture_pct <= 100:
        raise ValueError("Soil moisture must be a finite percentage from 0 to 100")
    if not isfinite(temperature_c) or not isfinite(now) or not isfinite(pump_cooldown_s):
        raise ValueError("Temperature and current time must be finite")
    if last_pump_at is not None and not isfinite(last_pump_at):
        raise ValueError("Last pump time must be finite")
    if not all(
        isfinite(value)
        for value in (
            critical_soil_pct,
            low_soil_pct,
            fan_on_temperature_c,
            fan_hot_temperature_c,
        )
    ):
        raise ValueError("Control thresholds must be finite")
    if pump_cooldown_s < 0:
        raise ValueError("Pump cooldown must not be negative")
    if not 0 < critical_soil_pct < low_soil_pct <= 100:
        raise ValueError("Soil thresholds must satisfy 0 < critical < low <= 100")
    if fan_on_temperature_c >= fan_hot_temperature_c:
        raise ValueError("Fan temperature thresholds must be strictly increasing")

    if _at_least(soil_moisture_pct, low_soil_pct):
        pump_seconds, pump_reason = 0, "SOIL_OK"
    elif last_pump_at is not None and now - last_pump_at < pump_cooldown_s:
        pump_seconds, pump_reason = 0, "COOLDOWN"
    elif _below(soil_moisture_pct, critical_soil_pct):
        pump_seconds, pump_reason = 3, "SOIL_CRITICAL"
    elif _at_least(soil_moisture_pct, critical_soil_pct) and _below(
        soil_moisture_pct,
        low_soil_pct,
    ):
        pump_seconds, pump_reason = 1, "SOIL_LOW"
    else:
        pump_seconds, pump_reason = 0, "SOIL_OK"

    if _below(temperature_c, fan_on_temperature_c):
        fan_seconds, fan_reason = 0, "TEMP_OK"
    elif _below(temperature_c, fan_hot_temperature_c):
        fan_seconds, fan_reason = 2, "TEMP_WARM"
    else:
        fan_seconds, fan_reason = 3, "TEMP_HOT"

    return {
        "pump_seconds": pump_seconds,
        "pump_reason": pump_reason,
        "fan_seconds": fan_seconds,
        "fan_reason": fan_reason,
    }

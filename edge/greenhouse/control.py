from math import isfinite


def decide(
    soil_moisture_pct: float,
    temperature_c: float,
    last_pump_at: float | None,
    now: float,
    pump_cooldown_s: float = 60,
) -> dict[str, int | str]:
    if not isfinite(soil_moisture_pct) or not 0 <= soil_moisture_pct <= 100:
        raise ValueError("Soil moisture must be a finite percentage from 0 to 100")
    if not isfinite(temperature_c) or not isfinite(now):
        raise ValueError("Temperature and current time must be finite")
    if pump_cooldown_s < 0:
        raise ValueError("Pump cooldown must not be negative")

    if last_pump_at is not None and now - last_pump_at < pump_cooldown_s:
        pump_seconds, pump_reason = 0, "COOLDOWN"
    elif soil_moisture_pct < 25:
        pump_seconds, pump_reason = 3, "SOIL_CRITICAL"
    elif 25 < soil_moisture_pct < 50:
        pump_seconds, pump_reason = 1, "SOIL_LOW"
    else:
        pump_seconds, pump_reason = 0, "SOIL_OK"

    if temperature_c < 24:
        fan_seconds, fan_reason = 0, "TEMP_OK"
    elif 24 < temperature_c < 28:
        fan_seconds, fan_reason = 2, "TEMP_WARM"
    else:
        fan_seconds, fan_reason = 3, "TEMP_HOT"

    return {
        "pump_seconds": pump_seconds,
        "pump_reason": pump_reason,
        "fan_seconds": fan_seconds,
        "fan_reason": fan_reason,
    }

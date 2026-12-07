from math import isfinite, log


CIRCUIT_RESISTANCE = 10_000
STEINHART_HART_A = 0.00102228469493972
STEINHART_HART_B = 0.000253164556962025
STEINHART_HART_C = 0.0
SOIL_DRY_VALUE = 0.90
SOIL_WET_VALUE = 0.50


def temperature_c(
    adc_value: float,
    circuit_resistance: float = CIRCUIT_RESISTANCE,
    steinhart_hart_a: float = STEINHART_HART_A,
    steinhart_hart_b: float = STEINHART_HART_B,
    steinhart_hart_c: float = STEINHART_HART_C,
) -> float:
    if not isfinite(adc_value) or not 0 < adc_value < 1:
        raise ValueError(f"ADC reading must be between 0 and 1; received {adc_value}")
    if not all(
        isfinite(value)
        for value in (
            circuit_resistance,
            steinhart_hart_a,
            steinhart_hart_b,
            steinhart_hart_c,
        )
    ):
        raise ValueError("Thermistor calibration values must be finite")
    if circuit_resistance <= 0:
        raise ValueError("Circuit resistance must be positive")

    resistance = circuit_resistance * (1 - adc_value) / adc_value
    if not isfinite(resistance) or resistance <= 0:
        raise ValueError("Thermistor resistance must be finite and positive")
    log_resistance = log(resistance)
    inverse_temperature = (
        steinhart_hart_a
        + steinhart_hart_b * log_resistance
        + steinhart_hart_c * log_resistance**3
    )
    if not isfinite(inverse_temperature) or inverse_temperature <= 0:
        raise ValueError("Steinhart-Hart coefficients produce an invalid temperature")
    temperature_kelvin = 1 / inverse_temperature
    return temperature_kelvin - 273.15


def soil_moisture_pct(
    adc_value: float,
    dry_value: float = SOIL_DRY_VALUE,
    wet_value: float = SOIL_WET_VALUE,
) -> float:
    if not isfinite(adc_value):
        raise ValueError("ADC reading must be finite")
    if not isfinite(dry_value) or not isfinite(wet_value) or dry_value == wet_value:
        raise ValueError("Dry and wet calibration values must be finite and distinct")

    humidity_percent = 100 * (dry_value - adc_value) / (dry_value - wet_value)
    return max(0, min(100, humidity_percent))

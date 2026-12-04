from math import isfinite, log


CIRCUIT_RESISTANCE = 10_000
NOMINAL_TEMPERATURE_K = 298.15
NOMINAL_RESISTANCE = 10_000
THERMISTOR_BETA = 3950
SOIL_DRY_VALUE = 0.90
SOIL_WET_VALUE = 0.50


def temperature_c(
    adc_value: float,
    circuit_resistance: float = CIRCUIT_RESISTANCE,
    nominal_temperature_k: float = NOMINAL_TEMPERATURE_K,
    nominal_resistance: float = NOMINAL_RESISTANCE,
    beta: float = THERMISTOR_BETA,
) -> float:
    if not isfinite(adc_value) or not 0 < adc_value < 1:
        raise ValueError(f"ADC reading must be between 0 and 1; received {adc_value}")
    if not all(
        isfinite(value)
        for value in (
            circuit_resistance,
            nominal_temperature_k,
            nominal_resistance,
            beta,
        )
    ):
        raise ValueError("Thermistor calibration values must be finite")
    if circuit_resistance <= 0 or nominal_resistance <= 0 or beta <= 0:
        raise ValueError("Thermistor resistances and beta must be positive")
    if nominal_temperature_k <= 0:
        raise ValueError("Nominal temperature must be above absolute zero")

    resistance = circuit_resistance * (1 - adc_value) / adc_value
    temperature_kelvin = 1 / (
        log(resistance / nominal_resistance) / beta
        + 1 / nominal_temperature_k
    )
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

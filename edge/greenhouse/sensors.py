from math import log


CIRCUIT_RESISTANCE = 10_000
NOMINAL_TEMPERATURE_K = 298.15
NOMINAL_RESISTANCE = 10_000
THERMISTOR_BETA = 3950
SOIL_DRY_VALUE = 0.90
SOIL_WET_VALUE = 0.50


def temperature_c(adc_value: float) -> float:
    if not 0 < adc_value < 1:
        raise ValueError(f"ADC reading must be between 0 and 1; received {adc_value}")

    resistance = CIRCUIT_RESISTANCE * (1 - adc_value) / adc_value
    temperature_kelvin = 1 / (
        log(resistance / NOMINAL_RESISTANCE) / THERMISTOR_BETA
        + 1 / NOMINAL_TEMPERATURE_K
    )
    return temperature_kelvin - 273.15


def soil_moisture_pct(adc_value: float) -> float:
    humidity_percent = (
        100
        * (SOIL_DRY_VALUE - adc_value)
        / (SOIL_DRY_VALUE - SOIL_WET_VALUE)
    )
    return max(0, min(100, humidity_percent))

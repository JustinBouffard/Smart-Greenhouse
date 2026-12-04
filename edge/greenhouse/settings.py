import os
from dataclasses import dataclass
from math import isfinite
from typing import Mapping


@dataclass(frozen=True)
class Settings:
    device_id: str
    topic: str
    aws_host: str
    aws_port: int
    aws_root_ca: str
    aws_client_cert: str
    aws_private_key: str
    api_host: str
    api_port: int
    api_key: str
    manual_pump_duration_s: int
    circuit_resistance: float
    nominal_temperature_k: float
    nominal_resistance: float
    thermistor_beta: float
    soil_dry_value: float
    soil_wet_value: float
    pump_cooldown_s: float
    cycle_interval_s: float
    critical_soil_pct: float
    low_soil_pct: float
    fan_on_temperature_c: float
    fan_hot_temperature_c: float

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Settings":
        env = os.environ if environ is None else environ

        def required(name: str) -> str:
            value = env.get(name, "").strip()
            if not value:
                raise ValueError(f"{name} must be set in the environment")
            return value

        def number(name: str, default: str, cast: type[int] | type[float]) -> int | float:
            raw_value = env.get(name, default)
            try:
                return cast(raw_value)
            except ValueError as exc:
                raise ValueError(f"{name} must be a valid {cast.__name__}") from exc

        settings = cls(
            device_id=env.get("DEVICE_ID", "device_01").strip(),
            topic=env.get("TOPIC", "grafana/sensor_data").strip(),
            aws_host=required("AWS_HOST"),
            aws_port=int(number("AWS_PORT", "8883", int)),
            aws_root_ca=env.get("AWS_ROOT_CA", "/etc/greenhouse/certs/rootCA.pem"),
            aws_client_cert=env.get("AWS_CLIENT_CERT", "/etc/greenhouse/certs/device.crt"),
            aws_private_key=env.get("AWS_PRIVATE_KEY", "/etc/greenhouse/certs/device.key"),
            api_host=env.get("API_HOST", "127.0.0.1").strip(),
            api_port=int(number("API_PORT", "8080", int)),
            api_key=required("API_KEY"),
            manual_pump_duration_s=int(number("MANUAL_PUMP_DURATION_S", "3", int)),
            circuit_resistance=float(number("CIRCUIT_RESISTANCE", "10000", float)),
            nominal_temperature_k=float(number("NOMINAL_TEMPERATURE_K", "298.15", float)),
            nominal_resistance=float(number("NOMINAL_RESISTANCE", "10000", float)),
            thermistor_beta=float(number("THERMISTOR_BETA", "3950", float)),
            soil_dry_value=float(number("SOIL_DRY_VALUE", "0.90", float)),
            soil_wet_value=float(number("SOIL_WET_VALUE", "0.50", float)),
            pump_cooldown_s=float(number("PUMP_COOLDOWN_S", "60", float)),
            cycle_interval_s=float(number("CYCLE_INTERVAL_S", "5", float)),
            critical_soil_pct=float(number("CRITICAL_SOIL_PCT", "25", float)),
            low_soil_pct=float(number("LOW_SOIL_PCT", "50", float)),
            fan_on_temperature_c=float(number("FAN_ON_TEMPERATURE_C", "24", float)),
            fan_hot_temperature_c=float(number("FAN_HOT_TEMPERATURE_C", "28", float)),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if not self.device_id or not self.topic or not self.api_host:
            raise ValueError("DEVICE_ID, TOPIC, and API_HOST must not be empty")
        numeric_settings = (
            self.circuit_resistance,
            self.nominal_temperature_k,
            self.nominal_resistance,
            self.thermistor_beta,
            self.soil_dry_value,
            self.soil_wet_value,
            self.pump_cooldown_s,
            self.cycle_interval_s,
            self.critical_soil_pct,
            self.low_soil_pct,
            self.fan_on_temperature_c,
            self.fan_hot_temperature_c,
        )
        if not all(isfinite(value) for value in numeric_settings):
            raise ValueError("Numeric settings must be finite")
        if not 1 <= self.aws_port <= 65535 or not 1 <= self.api_port <= 65535:
            raise ValueError("AWS_PORT and API_PORT must be between 1 and 65535")
        if self.manual_pump_duration_s <= 0:
            raise ValueError("MANUAL_PUMP_DURATION_S must be positive")
        if self.circuit_resistance <= 0 or self.nominal_resistance <= 0:
            raise ValueError("Thermistor resistances must be positive")
        if self.nominal_temperature_k <= 0 or self.thermistor_beta <= 0:
            raise ValueError("Thermistor temperature and beta values must be positive")
        if self.soil_dry_value == self.soil_wet_value:
            raise ValueError("SOIL_DRY_VALUE and SOIL_WET_VALUE must differ")
        if self.pump_cooldown_s < 0 or self.cycle_interval_s <= 0:
            raise ValueError("Pump cooldown must be non-negative and cycle interval positive")
        if not 0 < self.critical_soil_pct < self.low_soil_pct <= 100:
            raise ValueError("Soil thresholds must satisfy 0 < critical < low <= 100")
        if self.fan_on_temperature_c >= self.fan_hot_temperature_c:
            raise ValueError("Fan temperature thresholds must be strictly increasing")

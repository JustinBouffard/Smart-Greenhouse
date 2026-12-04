import json
import logging
import threading
from datetime import datetime, timezone
from time import monotonic
from typing import Protocol

from edge.greenhouse.actuators import ActuatorRunner
from edge.greenhouse.api import create_app
from edge.greenhouse.control import decide
from edge.greenhouse.devices import create_devices
from edge.greenhouse.sensors import soil_moisture_pct, temperature_c
from edge.greenhouse.settings import Settings


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger(__name__)


class AnalogSensor(Protocol):
    value: float


def build_reading(
    settings: Settings,
    thermistor: AnalogSensor,
    moisture_sensor: AnalogSensor,
    actuators: ActuatorRunner,
    last_pump_at: float | None,
    now: float,
) -> tuple[dict[str, int | float | str], float | None]:
    temperature = temperature_c(
        thermistor.value,
        circuit_resistance=settings.circuit_resistance,
        nominal_temperature_k=settings.nominal_temperature_k,
        nominal_resistance=settings.nominal_resistance,
        beta=settings.thermistor_beta,
    )
    soil_pct = soil_moisture_pct(
        moisture_sensor.value,
        dry_value=settings.soil_dry_value,
        wet_value=settings.soil_wet_value,
    )
    decisions = decide(
        soil_pct,
        temperature,
        last_pump_at,
        now,
        pump_cooldown_s=settings.pump_cooldown_s,
        critical_soil_pct=settings.critical_soil_pct,
        low_soil_pct=settings.low_soil_pct,
        fan_on_temperature_c=settings.fan_on_temperature_c,
        fan_hot_temperature_c=settings.fan_hot_temperature_c,
    )

    pump_seconds = int(decisions["pump_seconds"])
    if pump_seconds and actuators.run("pump", pump_seconds, str(decisions["pump_reason"])):
        last_pump_at = now
    elif pump_seconds:
        decisions["pump_seconds"] = 0
        decisions["pump_reason"] = "ACTUATOR_BUSY"

    fan_seconds = int(decisions["fan_seconds"])
    if not actuators.run("fan", fan_seconds, str(decisions["fan_reason"])):
        decisions["fan_seconds"] = 0
        decisions["fan_reason"] = "ACTUATOR_BUSY"

    reading: dict[str, int | float | str] = {
        "device_id": settings.device_id,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "temperature_c": round(temperature, 1),
        "soil_moisture_pct": round(soil_pct, 1),
        **decisions,
    }
    return reading, last_pump_at


def main() -> None:
    settings = Settings.from_env()
    from AWSIoTPythonSDK.MQTTLib import AWSIoTMQTTClient
    import uvicorn

    devices = create_devices()
    actuators = ActuatorRunner(
        {"pump": devices.pump, "fan": devices.fan},
        logger=LOGGER,
    )

    mqtt_client = None
    connected = False
    api_server = None
    api_thread = None
    try:
        mqtt_client = AWSIoTMQTTClient(settings.device_id)
        mqtt_client.configureEndpoint(settings.aws_host, settings.aws_port)
        mqtt_client.configureCredentials(
            settings.aws_root_ca,
            settings.aws_private_key,
            settings.aws_client_cert,
        )
        mqtt_client.configureConnectDisconnectTimeout(10)
        mqtt_client.configureMQTTOperationTimeout(5)

        app = create_app(
            actuators,
            settings.api_key,
            settings.manual_pump_duration_s,
        )
        api_server = uvicorn.Server(
            uvicorn.Config(
                app,
                host=settings.api_host,
                port=settings.api_port,
                log_level="info",
            )
        )
        api_thread = threading.Thread(target=api_server.run, daemon=True)
        api_thread.start()
        startup_deadline = monotonic() + 10
        while not api_server.started:
            if not api_thread.is_alive():
                raise RuntimeError("FastAPI server stopped before it became ready")
            if monotonic() >= startup_deadline:
                raise TimeoutError("FastAPI server did not start within 10 seconds")
            threading.Event().wait(0.05)
        mqtt_client.connect()
        connected = True
        last_pump_at = None
        while True:
            cycle_start = monotonic()
            reading, last_pump_at = build_reading(
                settings,
                devices.thermistor,
                devices.soil_sensor,
                actuators,
                last_pump_at,
                cycle_start,
            )
            payload = json.dumps(reading)
            mqtt_client.publish(f"{settings.topic}/{settings.device_id}", payload, QoS=1)
            LOGGER.info("Published telemetry: %s", payload)
            remaining = settings.cycle_interval_s - (monotonic() - cycle_start)
            if remaining > 0:
                threading.Event().wait(remaining)
    except KeyboardInterrupt:
        LOGGER.info("Stopping greenhouse controller")
    finally:
        try:
            if api_server is not None and api_thread is not None:
                api_server.should_exit = True
                if api_thread.is_alive():
                    api_thread.join()
            for name in ("pump", "fan"):
                actuators.run(name, 0, "SHUTDOWN")
            if connected and mqtt_client is not None:
                mqtt_client.disconnect()
        finally:
            devices.close()

import json
import logging
import threading
from datetime import datetime, timezone
from time import monotonic
from typing import Protocol

from edge.greenhouse.alarms import AlarmMonitor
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
    alarms: AlarmMonitor,
    last_pump_at: float | None,
    now: float,
) -> tuple[dict[str, object], float | None]:
    temperature = temperature_c(
        thermistor.value,
        circuit_resistance=settings.circuit_resistance,
        steinhart_hart_a=settings.thermistor_sh_a,
        steinhart_hart_b=settings.thermistor_sh_b,
        steinhart_hart_c=settings.thermistor_sh_c,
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
    alarm_events = alarms.update(temperature, soil_pct)
    for event in alarm_events:
        log = LOGGER.warning if event["state"] == "RAISED" else LOGGER.info
        log("Alarm %s %s", event["name"], event["state"].lower())

    pump_seconds = int(decisions["pump_seconds"])
    pump_reason = str(decisions["pump_reason"])
    if pump_seconds and actuators.run("pump", pump_seconds, pump_reason):
        last_pump_at = now
    elif pump_seconds:
        decisions["pump_seconds"] = 0
        decisions["pump_reason"] = "ACTUATOR_BUSY"
    elif pump_reason == "SOIL_OK":
        actuators.run("pump", 0, pump_reason)

    fan_seconds = int(decisions["fan_seconds"])
    if not actuators.run("fan", fan_seconds, str(decisions["fan_reason"])):
        decisions["fan_seconds"] = 0
        decisions["fan_reason"] = "ACTUATOR_BUSY"

    timestamp = datetime.now(timezone.utc)
    reading: dict[str, object] = {
        "device_id": settings.device_id,
        "timestamp": timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ts": int(timestamp.timestamp()),
        "temperature_c": round(temperature, 1),
        "soil_moisture_pct": round(soil_pct, 1),
        **decisions,
        "temp_high": int(alarms.is_active("TEMP_HIGH")),
        "soil_low": int(alarms.is_active("SOIL_LOW")),
        "alarm_events": alarm_events,
    }
    return reading, last_pump_at


def main() -> None:
    devices = None
    actuators = None
    mqtt_client = None
    connected = False
    api_server = None
    api_thread = None
    try:
        settings = Settings.from_env()
        from AWSIoTPythonSDK.MQTTLib import AWSIoTMQTTClient
        import uvicorn

        devices = create_devices(settings)
        actuators = ActuatorRunner(
            {"pump": devices.pump, "fan": devices.fan},
            logger=LOGGER,
        )
        alarms = AlarmMonitor(
            temp_high_raise_c=settings.temp_high_raise_c,
            temp_high_clear_c=settings.temp_high_clear_c,
            soil_low_raise_pct=settings.soil_low_raise_pct,
            soil_low_clear_pct=settings.soil_low_clear_pct,
        )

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
                alarms,
                last_pump_at,
                cycle_start,
            )
            payload = json.dumps(reading)
            mqtt_client.publish(settings.telemetry_topic, payload, QoS=1)
            LOGGER.info("Published telemetry: %s", payload)
            remaining = settings.cycle_interval_s - (monotonic() - cycle_start)
            if remaining > 0:
                threading.Event().wait(remaining)
    except KeyboardInterrupt:
        LOGGER.info("Stopping greenhouse controller")
    except Exception:
        LOGGER.exception("Greenhouse controller failed")
        raise
    finally:
        try:
            if api_server is not None and api_thread is not None:
                api_server.should_exit = True
                if api_thread.is_alive():
                    api_thread.join()
            if actuators is not None:
                for name in ("pump", "fan"):
                    actuators.run(name, 0, "SHUTDOWN")
            if connected and mqtt_client is not None:
                mqtt_client.disconnect()
        finally:
            if devices is not None:
                devices.close()

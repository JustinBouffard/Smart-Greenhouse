from AWSIoTPythonSDK.MQTTLib import AWSIoTMQTTClient
from gpiozero import MCP3008, OutputDevice
from math import log
import config
import json
import logging
import threading
from datetime import datetime, timezone
from time import monotonic

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
LOGGER = logging.getLogger(__name__)

THERMISTOR = MCP3008(channel=0)
HUMIDITY_SENSOR = MCP3008(channel=1)
PUMP = OutputDevice(17, active_high=True, initial_value=False)
FAN = OutputDevice(27, active_high=True, initial_value=False)

# Thermistor calibration values from Lab 2.
CIRCUIT_RESISTANCE = 10_000
NOMINAL_TEMPERATURE_K = 298.15
NOMINAL_RESISTANCE = 10_000
B = 3950

# Analog humidity calibration values from Lab 3.
DRY_VALUE = 0.90
WET_VALUE = 0.50
PUMP_COOLDOWN_S = 60
CYCLE_INTERVAL_S = 5

ACTUATORS = {"pump": PUMP, "fan": FAN}
_actuator_lock = threading.Lock()
_actuator_timers = {"pump": None, "fan": None}
_actuator_generations = {"pump": 0, "fan": 0}


def read_temperature_c() -> float:
    value = THERMISTOR.value
    if not 0 < value < 1:
        raise ValueError(f"ADC reading must be between 0 and 1; received {value}")

    resistance = CIRCUIT_RESISTANCE * (1 - value) / value
    temperature_kelvin = 1 / (
        log(resistance / NOMINAL_RESISTANCE) / B
        + 1 / NOMINAL_TEMPERATURE_K
    )
    return temperature_kelvin - 273.15


def read_humidity_pct() -> float:
    value = HUMIDITY_SENSOR.value
    humidity_percent = 100 * (DRY_VALUE - value) / (DRY_VALUE - WET_VALUE)
    return max(0, min(100, humidity_percent))


def decide(soil_pct: float, temperature_c: float, last_pump_at: float | None, now: float) -> dict:
    if last_pump_at is not None and now - last_pump_at < PUMP_COOLDOWN_S:
        pump_seconds, pump_reason = 0, "COOLDOWN"
    elif soil_pct < 25:
        pump_seconds, pump_reason = 3, "SOIL_CRITICAL"
    elif soil_pct < 50:
        pump_seconds, pump_reason = 1, "SOIL_LOW"
    else:
        pump_seconds, pump_reason = 0, "SOIL_OK"

    if temperature_c < 24:
        fan_seconds, fan_reason = 0, "TEMP_OK"
    elif temperature_c < 28:
        fan_seconds, fan_reason = 2, "TEMP_WARM"
    else:
        fan_seconds, fan_reason = 3, "TEMP_HOT"

    return {
        "pump_seconds": pump_seconds,
        "pump_reason": pump_reason,
        "fan_seconds": fan_seconds,
        "fan_reason": fan_reason,
    }


def _turn_off(name: str, reason: str, generation: int) -> None:
    with _actuator_lock:
        if generation != _actuator_generations[name]:
            return
        ACTUATORS[name].off()
        _actuator_timers[name] = None
        LOGGER.info("%s off (reason=%s)", name, reason)


def run_actuator(name: str, seconds: int, reason: str) -> bool:
    with _actuator_lock:
        timer = _actuator_timers[name]
        if seconds == 0:
            _actuator_generations[name] += 1
            if timer is not None:
                timer.cancel()
                _actuator_timers[name] = None
            ACTUATORS[name].off()
            LOGGER.info("%s off (reason=%s)", name, reason)
            return True
        if timer is not None and timer.is_alive():
            LOGGER.info("%s action skipped; already active (reason=%s)", name, reason)
            return False

        ACTUATORS[name].on()
        _actuator_generations[name] += 1
        generation = _actuator_generations[name]
        LOGGER.info("%s on for %d seconds (reason=%s)", name, seconds, reason)
        timer = threading.Timer(seconds, _turn_off, args=(name, reason, generation))
        timer.daemon = True
        _actuator_timers[name] = timer
        timer.start()
        return True


def build_reading(last_pump_at: float | None, now: float) -> tuple[dict, float | None]:
    temperature_c = read_temperature_c()
    humidity_pct = read_humidity_pct()
    decisions = decide(humidity_pct, temperature_c, last_pump_at, now)

    pump_seconds = decisions["pump_seconds"]
    if pump_seconds and run_actuator("pump", pump_seconds, decisions["pump_reason"]):
        last_pump_at = now
    elif pump_seconds:
        decisions["pump_seconds"] = 0
        decisions["pump_reason"] = "ACTUATOR_BUSY"

    if not run_actuator("fan", decisions["fan_seconds"], decisions["fan_reason"]):
        decisions["fan_seconds"] = 0
        decisions["fan_reason"] = "ACTUATOR_BUSY"

    reading = {
        "device_id": config.DEVICE_ID,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "temperature_c": round(temperature_c, 1),
        "soil_moisture_pct": round(humidity_pct, 1),
        **decisions,
    }
    return reading, last_pump_at


def main() -> None:
    mqtt_client = AWSIoTMQTTClient(config.DEVICE_ID)
    mqtt_client.configureEndpoint(config.AWS_HOST, config.AWS_PORT)
    mqtt_client.configureCredentials(
        config.AWS_ROOT_CA,
        config.AWS_PRIVATE_KEY,
        config.AWS_CLIENT_CERT,
    )
    mqtt_client.configureConnectDisconnectTimeout(config.CONN_DISCONN_TIMEOUT)
    mqtt_client.configureMQTTOperationTimeout(config.MQTT_OPER_TIMEOUT)
    mqtt_client.connect()

    topic = f"{config.TOPIC}/{config.DEVICE_ID}"
    last_pump_at = None
    try:
        while True:
            cycle_start = monotonic()
            try:
                reading, last_pump_at = build_reading(last_pump_at, cycle_start)
                payload = json.dumps(reading)
                mqtt_client.publish(topic, payload, QoS=1)
                LOGGER.info("Published to %s: %s", topic, payload)
            except Exception:
                LOGGER.exception("Sensor, actuator, or MQTT cycle failed")
                raise

            remaining = CYCLE_INTERVAL_S - (monotonic() - cycle_start)
            if remaining > 0:
                threading.Event().wait(remaining)
    except KeyboardInterrupt:
        LOGGER.info("Stopping greenhouse controller")
    finally:
        mqtt_client.disconnect()
        for name in ACTUATORS:
            run_actuator(name, 0, "SHUTDOWN")
        for device in (THERMISTOR, HUMIDITY_SENSOR, PUMP, FAN):
            device.close()


if __name__ == "__main__":
    main()

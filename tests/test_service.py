import unittest

from edge.greenhouse.actuators import ActuatorRunner
from edge.greenhouse.service import build_reading
from edge.greenhouse.settings import Settings


class FakeSensor:
    def __init__(self, value):
        self.value = value


class FakeSwitch:
    def __init__(self):
        self.active = False

    def on(self):
        self.active = True

    def off(self):
        self.active = False


class ImmediateTimer:
    def __init__(self, interval, function, args):
        self.interval = interval
        self.function = function
        self.args = args
        self.daemon = False

    def start(self):
        pass

    def is_alive(self):
        return False

    def cancel(self):
        pass


class ServiceReadingTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings.from_env(
            {"AWS_HOST": "iot.example.test", "API_KEY": "test-key"}
        )
        self.pump = FakeSwitch()
        self.fan = FakeSwitch()
        self.actuators = ActuatorRunner(
            {"pump": self.pump, "fan": self.fan},
            timer_factory=ImmediateTimer,
        )

    def test_builds_calibrated_reading_and_applies_decisions(self):
        reading, last_pump_at = build_reading(
            self.settings,
            FakeSensor(0.5),
            FakeSensor(0.6),
            self.actuators,
            None,
            100,
        )

        self.assertEqual(reading["temperature_c"], 25.0)
        self.assertEqual(reading["soil_moisture_pct"], 75.0)
        self.assertEqual(reading["fan_seconds"], 2)
        self.assertEqual(reading["fan_reason"], "TEMP_WARM")
        self.assertEqual(last_pump_at, None)

    def test_critical_soil_updates_last_pump_time(self):
        reading, last_pump_at = build_reading(
            self.settings,
            FakeSensor(0.5),
            FakeSensor(0.84),
            self.actuators,
            None,
            100,
        )

        self.assertEqual(reading["pump_reason"], "SOIL_CRITICAL")
        self.assertEqual(reading["pump_seconds"], 3)
        self.assertEqual(last_pump_at, 100)


if __name__ == "__main__":
    unittest.main()

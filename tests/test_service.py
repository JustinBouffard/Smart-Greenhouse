import unittest

from edge.greenhouse.alarms import AlarmMonitor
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
        self.alarms = AlarmMonitor(
            temp_high_raise_c=self.settings.temp_high_raise_c,
            temp_high_clear_c=self.settings.temp_high_clear_c,
            soil_low_raise_pct=self.settings.soil_low_raise_pct,
            soil_low_clear_pct=self.settings.soil_low_clear_pct,
        )

    def test_builds_calibrated_reading_and_applies_decisions(self):
        reading, last_pump_at = build_reading(
            self.settings,
            FakeSensor(0.5),
            FakeSensor(0.6),
            self.actuators,
            self.alarms,
            None,
            100,
        )

        self.assertEqual(reading["temperature_c"], 25.0)
        self.assertEqual(reading["soil_moisture_pct"], 75.0)
        self.assertEqual(reading["fan_seconds"], 2)
        self.assertEqual(reading["fan_reason"], "TEMP_WARM")
        self.assertIsInstance(reading["ts"], int)
        self.assertEqual((reading["temp_high"], reading["soil_low"]), (0, 0))
        self.assertEqual(last_pump_at, None)

    def test_critical_soil_updates_last_pump_time(self):
        reading, last_pump_at = build_reading(
            self.settings,
            FakeSensor(0.5),
            FakeSensor(0.84),
            self.actuators,
            self.alarms,
            None,
            100,
        )

        self.assertEqual(reading["pump_reason"], "SOIL_CRITICAL")
        self.assertEqual(reading["pump_seconds"], 3)
        self.assertEqual(last_pump_at, 100)

    def test_wet_soil_stops_an_active_pump_during_cooldown(self):
        self.pump.on()

        reading, last_pump_at = build_reading(
            self.settings,
            FakeSensor(0.5),
            FakeSensor(0.50),
            self.actuators,
            self.alarms,
            100,
            105,
        )

        self.assertEqual(reading["soil_moisture_pct"], 100)
        self.assertEqual(reading["pump_reason"], "SOIL_OK")
        self.assertEqual(reading["pump_seconds"], 0)
        self.assertFalse(self.pump.active)
        self.assertEqual(last_pump_at, 100)

    def test_alarm_edges_are_published_with_telemetry(self):
        raised, last_pump_at = build_reading(
            self.settings,
            FakeSensor(0.60),
            FakeSensor(0.84),
            self.actuators,
            self.alarms,
            None,
            100,
        )

        self.assertEqual(
            raised["alarm_events"],
            [
                {"name": "TEMP_HIGH", "state": "RAISED"},
                {"name": "SOIL_LOW", "state": "RAISED"},
            ],
        )
        self.assertEqual((raised["temp_high"], raised["soil_low"]), (1, 1))

        stable, _ = build_reading(
            self.settings, FakeSensor(0.60), FakeSensor(0.84),
            self.actuators, self.alarms, last_pump_at, 100.5,
        )
        self.assertEqual(stable["alarm_events"], [])
        self.assertEqual((stable["temp_high"], stable["soil_low"]), (1, 1))

        cleared, _ = build_reading(
            self.settings,
            FakeSensor(0.50),
            FakeSensor(0.75),
            self.actuators,
            self.alarms,
            last_pump_at,
            101,
        )
        self.assertEqual(
            cleared["alarm_events"],
            [
                {"name": "TEMP_HIGH", "state": "CLEARED"},
                {"name": "SOIL_LOW", "state": "CLEARED"},
            ],
        )
        self.assertEqual((cleared["temp_high"], cleared["soil_low"]), (0, 0))


if __name__ == "__main__":
    unittest.main()

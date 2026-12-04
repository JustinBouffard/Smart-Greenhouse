import unittest

from edge.greenhouse.settings import Settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.environ = {
            "AWS_HOST": "iot.example.test",
            "API_KEY": "test-key",
        }

    def test_reads_defaults_and_overrides_from_environment(self):
        self.environ["DEVICE_ID"] = "greenhouse-12"
        self.environ["PUMP_COOLDOWN_S"] = "90"
        settings = Settings.from_env(self.environ)

        self.assertEqual(settings.device_id, "greenhouse-12")
        self.assertEqual(settings.pump_cooldown_s, 90)
        self.assertEqual(settings.aws_host, "iot.example.test")

    def test_missing_required_secrets_are_reported(self):
        with self.assertRaisesRegex(ValueError, "AWS_HOST"):
            Settings.from_env({"API_KEY": "test-key"})

        with self.assertRaisesRegex(ValueError, "API_KEY"):
            Settings.from_env({"AWS_HOST": "iot.example.test"})

    def test_invalid_sensor_calibration_is_rejected(self):
        self.environ["SOIL_WET_VALUE"] = "0.90"
        with self.assertRaisesRegex(ValueError, "must differ"):
            Settings.from_env(self.environ)

    def test_invalid_ports_are_rejected(self):
        self.environ["API_PORT"] = "70000"
        with self.assertRaisesRegex(ValueError, "PORT"):
            Settings.from_env(self.environ)

    def test_manual_pump_duration_must_be_positive(self):
        self.environ["MANUAL_PUMP_DURATION_S"] = "0"
        with self.assertRaisesRegex(ValueError, "MANUAL_PUMP_DURATION_S"):
            Settings.from_env(self.environ)

    def test_non_finite_threshold_is_rejected(self):
        self.environ["PUMP_COOLDOWN_S"] = "nan"
        with self.assertRaisesRegex(ValueError, "finite"):
            Settings.from_env(self.environ)


if __name__ == "__main__":
    unittest.main()

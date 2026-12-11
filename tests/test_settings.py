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
        self.environ["THERMISTOR_SH_C"] = "0.0000000876741"
        self.environ["PUMP_ACTIVE_HIGH"] = "false"
        self.environ["FAN_GPIO_PIN"] = "22"
        settings = Settings.from_env(self.environ)

        self.assertEqual(settings.device_id, "greenhouse-12")
        self.assertEqual(settings.pump_cooldown_s, 90)
        self.assertEqual(settings.aws_host, "iot.example.test")
        self.assertEqual(settings.thermistor_sh_c, 0.0000000876741)
        self.assertEqual(settings.pump_gpio_pin, 4)
        self.assertFalse(settings.pump_active_high)
        self.assertEqual(settings.fan_gpio_pin, 22)

    def test_device_id_and_topic_match_the_cloud_stack(self):
        settings = Settings.from_env(self.environ)
        self.assertEqual(settings.device_id, "device_01")
        self.assertEqual(settings.aws_port, 8883)
        self.assertEqual(settings.telemetry_topic, "greenHouse/device_01/telemetry")
        self.assertEqual(
            Settings.from_env({**self.environ, "TOPIC": "greenHouse"}).telemetry_topic,
            "greenHouse/device_01/telemetry",
        )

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

    def test_invalid_boolean_and_gpio_values_are_rejected(self):
        self.environ["PUMP_ACTIVE_HIGH"] = "sometimes"
        with self.assertRaisesRegex(ValueError, "PUMP_ACTIVE_HIGH"):
            Settings.from_env(self.environ)

        self.environ["PUMP_ACTIVE_HIGH"] = "false"
        self.environ["FAN_GPIO_PIN"] = "4"
        with self.assertRaisesRegex(ValueError, "different GPIO pins"):
            Settings.from_env(self.environ)

    def test_alarm_thresholds_are_configurable_and_validated(self):
        self.environ["TEMP_HIGH_RAISE_C"] = "29"
        self.environ["TEMP_HIGH_CLEAR_C"] = "26"
        self.environ["SOIL_LOW_RAISE_PCT"] = "20"
        self.environ["SOIL_LOW_CLEAR_PCT"] = "35"
        settings = Settings.from_env(self.environ)

        self.assertEqual(settings.temp_high_raise_c, 29)
        self.assertEqual(settings.temp_high_clear_c, 26)
        self.assertEqual(settings.soil_low_raise_pct, 20)
        self.assertEqual(settings.soil_low_clear_pct, 35)

        self.environ["TEMP_HIGH_CLEAR_C"] = "29"
        with self.assertRaisesRegex(ValueError, "TEMP_HIGH_CLEAR_C"):
            Settings.from_env(self.environ)


if __name__ == "__main__":
    unittest.main()

import unittest

from edge.greenhouse.control import decide


class ControlDecisionTests(unittest.TestCase):
    def test_critical_soil_runs_pump_for_three_seconds(self):
        decision = decide(24.9, 20, None, 100)
        self.assertEqual((decision["pump_seconds"], decision["pump_reason"]), (3, "SOIL_CRITICAL"))

    def test_low_soil_runs_pump_for_one_second(self):
        decision = decide(30, 20, None, 100)
        self.assertEqual((decision["pump_seconds"], decision["pump_reason"]), (1, "SOIL_LOW"))

    def test_exact_critical_threshold_runs_low_soil_action(self):
        decision = decide(25, 20, None, 100)
        self.assertEqual((decision["pump_seconds"], decision["pump_reason"]), (1, "SOIL_LOW"))

    def test_exact_low_soil_threshold_defers_watering(self):
        decision = decide(50, 20, None, 100)
        self.assertEqual((decision["pump_seconds"], decision["pump_reason"]), (0, "SOIL_OK"))

    def test_cooldown_suppresses_watering(self):
        decision = decide(10, 20, 50, 109)
        self.assertEqual((decision["pump_seconds"], decision["pump_reason"]), (0, "COOLDOWN"))

    def test_wet_soil_overrides_cooldown(self):
        decision = decide(100, 20, 100, 105)
        self.assertEqual((decision["pump_seconds"], decision["pump_reason"]), (0, "SOIL_OK"))

    def test_exact_temperature_thresholds_follow_table(self):
        at_24 = decide(60, 24, None, 100)
        at_28 = decide(60, 28, None, 100)
        self.assertEqual((at_24["fan_seconds"], at_24["fan_reason"]), (2, "TEMP_WARM"))
        self.assertEqual((at_28["fan_seconds"], at_28["fan_reason"]), (3, "TEMP_HOT"))

    def test_warm_and_hot_temperature_actions(self):
        warm = decide(60, 26, None, 100)
        hot = decide(60, 30, None, 100)
        self.assertEqual((warm["fan_seconds"], warm["fan_reason"]), (2, "TEMP_WARM"))
        self.assertEqual((hot["fan_seconds"], hot["fan_reason"]), (3, "TEMP_HOT"))

    def test_invalid_moisture_percentage_is_rejected(self):
        with self.assertRaises(ValueError):
            decide(101, 20, None, 100)


if __name__ == "__main__":
    unittest.main()

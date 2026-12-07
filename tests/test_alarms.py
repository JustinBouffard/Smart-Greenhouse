import unittest

from edge.greenhouse.alarms import AlarmMonitor


class AlarmMonitorTests(unittest.TestCase):
    def test_alarms_raise_and_clear_only_when_thresholds_are_crossed(self):
        alarms = AlarmMonitor()

        self.assertEqual(alarms.update(26.9, 25), [])
        self.assertEqual(
            alarms.update(27, 24.9),
            [
                {"name": "TEMP_HIGH", "state": "RAISED"},
                {"name": "SOIL_LOW", "state": "RAISED"},
            ],
        )
        self.assertEqual(alarms.update(26, 27), [])
        self.assertEqual(
            alarms.update(25, 30),
            [
                {"name": "TEMP_HIGH", "state": "CLEARED"},
                {"name": "SOIL_LOW", "state": "CLEARED"},
            ],
        )
        self.assertEqual(alarms.update(25, 30), [])


if __name__ == "__main__":
    unittest.main()

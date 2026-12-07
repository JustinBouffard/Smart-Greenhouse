import logging
import unittest

from edge.greenhouse.actuators import ActuatorRunner


class FakeSwitch:
    def __init__(self):
        self.active = False

    def on(self):
        self.active = True

    def off(self):
        self.active = False


class FakeTimer:
    def __init__(self, interval, function, args):
        self.interval = interval
        self.function = function
        self.args = args
        self.started = False
        self.cancelled = False
        self.daemon = False

    def start(self):
        self.started = True

    def is_alive(self):
        return self.started and not self.cancelled

    def cancel(self):
        self.cancelled = True

    def fire(self):
        self.function(*self.args)


class ActuatorRunnerTests(unittest.TestCase):
    def setUp(self):
        self.pump = FakeSwitch()
        self.timers = []

        def timer_factory(interval, function, args):
            timer = FakeTimer(interval, function, args)
            self.timers.append(timer)
            return timer

        self.runner = ActuatorRunner(
            {"pump": self.pump},
            timer_factory=timer_factory,
            logger=logging.getLogger("test.actuators"),
        )

    def test_runs_for_duration_then_logs_reason_when_off(self):
        with self.assertLogs("test.actuators", level="INFO") as logs:
            self.assertTrue(self.runner.run("pump", 3, "SOIL_CRITICAL"))
            self.timers[0].fire()

        self.assertEqual(self.timers[0].interval, 3)
        self.assertFalse(self.pump.active)
        self.assertIn("pump on for 3 seconds (reason=SOIL_CRITICAL)", logs.output[0])
        self.assertIn("pump off (reason=SOIL_CRITICAL)", logs.output[1])

    def test_skips_a_second_action_while_actuator_is_active(self):
        self.runner.run("pump", 3, "SOIL_CRITICAL")
        self.assertFalse(self.runner.run("pump", 1, "SOIL_LOW"))
        self.assertEqual(len(self.timers), 1)

    def test_manual_off_cancels_timer_and_stale_timer_cannot_reactivate_state(self):
        self.runner.run("pump", 3, "SOIL_CRITICAL")
        timer = self.timers[0]
        self.runner.run("pump", 0, "SHUTDOWN")
        timer.fire()

        self.assertTrue(timer.cancelled)
        self.assertFalse(self.pump.active)

    def test_negative_duration_is_rejected(self):
        with self.assertRaises(ValueError):
            self.runner.run("pump", -1, "INVALID")


if __name__ == "__main__":
    unittest.main()

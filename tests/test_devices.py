import unittest
from unittest.mock import Mock, call, patch

from edge.greenhouse.devices import create_devices
from edge.greenhouse.settings import Settings


class DeviceConfigurationTests(unittest.TestCase):
    def test_pump_uses_bcm_gpio4_with_the_verified_active_low_polarity(self):
        gpiozero = Mock()
        settings = Settings.from_env(
            {"AWS_HOST": "iot.example.test", "API_KEY": "test-key"}
        )

        with patch.dict("sys.modules", {"gpiozero": gpiozero}):
            create_devices(settings)

        gpiozero.MCP3008.assert_has_calls([call(channel=0), call(channel=1)])
        gpiozero.OutputDevice.assert_has_calls(
            [
                call(4, active_high=False, initial_value=False),
                call(27, active_high=True, initial_value=False),
            ]
        )


if __name__ == "__main__":
    unittest.main()

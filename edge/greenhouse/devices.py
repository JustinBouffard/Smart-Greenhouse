from dataclasses import dataclass
from typing import Protocol

from edge.greenhouse.actuators import Switchable
from edge.greenhouse.settings import Settings


class Closeable(Protocol):
    def close(self) -> None: ...


class AnalogInput(Closeable, Protocol):
    value: float


class CloseableSwitch(Switchable, Closeable, Protocol):
    pass


@dataclass(frozen=True)
class GreenhouseDevices:
    thermistor: AnalogInput
    soil_sensor: AnalogInput
    pump: CloseableSwitch
    fan: CloseableSwitch

    def close(self) -> None:
        for device in (self.thermistor, self.soil_sensor, self.pump, self.fan):
            device.close()


def create_devices(settings: Settings) -> GreenhouseDevices:
    from gpiozero import MCP3008, OutputDevice

    return GreenhouseDevices(
        thermistor=MCP3008(channel=settings.thermistor_channel),
        soil_sensor=MCP3008(channel=settings.soil_sensor_channel),
        pump=OutputDevice(
            settings.pump_gpio_pin,
            active_high=settings.pump_active_high,
            initial_value=False,
        ),
        fan=OutputDevice(
            settings.fan_gpio_pin,
            active_high=settings.fan_active_high,
            initial_value=False,
        ),
    )

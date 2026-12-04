from dataclasses import dataclass
from typing import Protocol

from edge.greenhouse.actuators import Switchable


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


def create_devices() -> GreenhouseDevices:
    from gpiozero import MCP3008, OutputDevice

    return GreenhouseDevices(
        thermistor=MCP3008(channel=0),
        soil_sensor=MCP3008(channel=1),
        pump=OutputDevice(17, active_high=True, initial_value=False),
        fan=OutputDevice(27, active_high=True, initial_value=False),
    )

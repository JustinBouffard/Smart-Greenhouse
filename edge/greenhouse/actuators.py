import logging
import threading
from collections.abc import Mapping
from typing import Callable, Protocol


class Switchable(Protocol):
    def on(self) -> None: ...

    def off(self) -> None: ...


class Timer(Protocol):
    daemon: bool

    def start(self) -> None: ...

    def is_alive(self) -> bool: ...

    def cancel(self) -> None: ...


class ActuatorRunner:
    def __init__(
        self,
        actuators: Mapping[str, Switchable],
        timer_factory: Callable[..., Timer] = threading.Timer,
        logger: logging.Logger | None = None,
    ) -> None:
        self._actuators = actuators
        self._timer_factory = timer_factory
        self._logger = logger or logging.getLogger(__name__)
        self._lock = threading.Lock()
        self._timers: dict[str, Timer | None] = {name: None for name in actuators}
        self._generations = {name: 0 for name in actuators}

    def run(self, name: str, seconds: int, reason: str) -> bool:
        if name not in self._actuators:
            raise KeyError(f"Unknown actuator: {name}")
        if seconds < 0:
            raise ValueError("Actuator duration must not be negative")

        with self._lock:
            timer = self._timers[name]
            if seconds == 0:
                self._generations[name] += 1
                if timer is not None:
                    timer.cancel()
                    self._timers[name] = None
                self._actuators[name].off()
                self._logger.info("%s off (reason=%s)", name, reason)
                return True

            if timer is not None and timer.is_alive():
                self._logger.info("%s action skipped; already active (reason=%s)", name, reason)
                return False

            self._actuators[name].on()
            self._generations[name] += 1
            generation = self._generations[name]
            timer = self._timer_factory(
                seconds,
                self._turn_off,
                args=(name, reason, generation),
            )
            timer.daemon = True
            self._timers[name] = timer
            try:
                timer.start()
            except Exception:
                self._timers[name] = None
                self._actuators[name].off()
                raise
            self._logger.info("%s on for %d seconds (reason=%s)", name, seconds, reason)
            return True

    def _turn_off(self, name: str, reason: str, generation: int) -> None:
        with self._lock:
            if generation != self._generations[name]:
                return
            self._actuators[name].off()
            self._timers[name] = None
            self._logger.info("%s off (reason=%s)", name, reason)

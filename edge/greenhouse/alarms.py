from math import isclose


class AlarmMonitor:
    def __init__(
        self,
        temp_high_raise_c: float = 27,
        temp_high_clear_c: float = 25,
        soil_low_raise_pct: float = 25,
        soil_low_clear_pct: float = 30,
    ) -> None:
        self._temp_high_raise_c = temp_high_raise_c
        self._temp_high_clear_c = temp_high_clear_c
        self._soil_low_raise_pct = soil_low_raise_pct
        self._soil_low_clear_pct = soil_low_clear_pct
        self._active = {"TEMP_HIGH": False, "SOIL_LOW": False}

    def is_active(self, name: str) -> bool:
        return self._active[name]

    def update(
        self,
        temperature_c: float,
        soil_moisture_pct: float,
    ) -> list[dict[str, str]]:
        events: list[dict[str, str]] = []
        readings = (
            ("TEMP_HIGH", temperature_c, self._temp_high_raise_c, self._temp_high_clear_c, True),
            (
                "SOIL_LOW",
                soil_moisture_pct,
                self._soil_low_raise_pct,
                self._soil_low_clear_pct,
                False,
            ),
        )

        for name, value, raise_at, clear_at, high_alarm in readings:
            active = self._active[name]
            near_raise = isclose(value, raise_at, rel_tol=0, abs_tol=1e-9)
            near_clear = isclose(value, clear_at, rel_tol=0, abs_tol=1e-9)
            should_raise = (
                value > raise_at or near_raise
                if high_alarm
                else value < raise_at and not near_raise
            )
            should_clear = (
                value < clear_at or near_clear
                if high_alarm
                else value > clear_at or near_clear
            )
            if not active and should_raise:
                self._active[name] = True
                events.append({"name": name, "state": "RAISED"})
            elif active and should_clear:
                self._active[name] = False
                events.append({"name": name, "state": "CLEARED"})

        return events

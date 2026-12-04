import hmac
from typing import Protocol

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse


class PumpActuator(Protocol):
    def run(self, name: str, seconds: int, reason: str) -> bool: ...


def create_app(
    actuators: PumpActuator,
    api_key: str,
    pump_duration_s: int,
) -> FastAPI:
    if not api_key:
        raise ValueError("API key must not be empty")
    if pump_duration_s <= 0:
        raise ValueError("Pump duration must be positive")

    expected_key = api_key.encode("utf-8")
    app = FastAPI(title="Greenhouse API")

    def require_api_key(
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> None:
        if x_api_key is None or not hmac.compare_digest(
            x_api_key.encode("utf-8"),
            expected_key,
        ):
            raise HTTPException(status_code=401, detail="Invalid or missing API key")

    @app.get("/api/v1/health", response_class=PlainTextResponse)
    def health() -> str:
        return "ok"

    @app.post("/pump", status_code=202, dependencies=[Depends(require_api_key)])
    def run_pump() -> dict[str, int | str]:
        if not actuators.run("pump", pump_duration_s, "MANUAL_API"):
            raise HTTPException(status_code=409, detail="Pump is already active")
        return {
            "status": "accepted",
            "pump_seconds": pump_duration_s,
            "reason": "MANUAL_API",
        }

    return app

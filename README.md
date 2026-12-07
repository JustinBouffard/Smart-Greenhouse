# Smart Greenhouse

## Introduction

A Raspberry Pi measures temperature and soil moisture, controls a water pump and fan, publishes telemetry to AWS IoT Core over MQTT, and provides an authenticated API for manual watering. The README is the project's main documentation and reporting source.

## GitHub-first workflow

- Set repository visibility according to course requirements and invite the instructor as a collaborator from day one.
- Use Git Flow: `main` for stable releases, `develop` for integration, and `feature/*` for work.
- Merge feature work to `develop` through pull requests approved by a teammate. Do not push directly to `develop`.
- Every teammate should make meaningful, attributable contributions.

## Solution Overview

The controller samples sensors every five seconds, converts readings to temperature and relative soil moisture, applies the control rules, logs decisions, and publishes MQTT telemetry.

![Greenhouse architecture](images/Architecture%20diagram.png)

## Components

### Hardware

| Image                                                                              | Component             | Purpose                       |
| ---------------------------------------------------------------------------------- | --------------------- | ----------------------------- |
| <img src="images/rpi.jpg" alt="Raspberry Pi" width="100">                          | Raspberry Pi 5 (4 GB) | Runs the controller           |
| <img src="images/mcp3008.jpg" alt="MCP3008 ADC" width="100">                       | MCP3008 ADC           | Converts analog sensor output |
| <img src="images/thermistor.webp" alt="Thermistor" width="100">                    | Thermistor module     | Measures temperature          |
| <img src="images/soil-moisture-sensor.jpg" alt="Soil moisture sensor" width="100"> | Soil-moisture sensor  | Measures soil moisture        |
| <img src="images/relay-module.webp" alt="Relay module" width="100">                | 5 V relay module      | Switches pump and fan         |
| <img src="images/water-pump.jpg" alt="Water pump" width="100">                     | 5 V water pump        | Waters the plant              |
| <img src="images/container-water.jpg" alt="Water reservoir" width="100">           | Water container       | Supplies the pump             |
| <img src="images/tube.jpg" alt="Water tube" width="100">                           | Plastic tubing        | Carries water                 |
| <img src="images/fan-palm.jpg" alt="Fan" width="100">                              | DC fan                | Ventilates the greenhouse     |
| <img src="images/dc-motor.jpg" alt="DC motor" width="100">                         | 5 V DC motor          | Project motor component       |
| <img src="images/container-soil.jpg" alt="Soil container" width="100">             | Soil container        | Holds plant and soil          |
| <img src="images/soil.jpg" alt="Soil" width="100">                                 | Soil and plant        | Growing medium                |

### Wiring

BCM numbering is used. Confirm module pin labels before applying power.

| Signal                   | Connection                    |
| ------------------------ | ----------------------------- |
| MCP3008 VDD/VREF         | 3.3 V                         |
| MCP3008 AGND/DGND        | Ground                        |
| MCP3008 CLK/DOUT/DIN/CS  | GPIO11/GPIO9/GPIO10/GPIO8     |
| Thermistor / soil sensor | MCP3008 channel 0 / channel 1 |
| Pump relay               | GPIO4, active low             |
| Fan relay                | GPIO27, active high           |

Power motors from an appropriate external supply, not a Pi GPIO pin. Keep electronics above the reservoir and protect wiring from water.

### Software, services, and accounts

- Raspberry Pi OS, Python 3.11+, and the `greenhouse` Linux service account.
- `edge/greenhouse/` Python package; GPIO Zero, FastAPI, and Uvicorn.
- `greenhouse.service` systemd unit.
- AWS account and IoT Core endpoint/certificates for MQTT telemetry.
- GitHub repository for source code and pull requests; instructor collaborator access is required.
- Grafana is not provisioned here; its image below is a mockup.

## Implementation

### Install and run

On the Pi, enable SPI, clone the repository, and install the runtime dependencies:

```bash
git clone <repository-url> greenhouse
cd greenhouse
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Set these variables in the shell for a manual run, or in `/etc/greenhouse/greenhouse.env` for systemd. Keep real keys and certificates outside Git:

```text
AWS_HOST=<your AWS IoT endpoint>
API_KEY=<generate a unique random key>
AWS_ROOT_CA=/etc/greenhouse/certs/rootCA.pem
AWS_CLIENT_CERT=/etc/greenhouse/certs/device.crt
AWS_PRIVATE_KEY=/etc/greenhouse/certs/device.key
API_HOST=127.0.0.1
API_PORT=8080
```

Run manually with `python -m edge.greenhouse`. Optional sensor, GPIO, alarm, and threshold settings are in `edge/greenhouse/settings.py`.

For systemd, install the app and environment:

```bash
sudo useradd --system --create-home --groups gpio greenhouse
sudo install -d -o greenhouse -g greenhouse /opt/greenhouse
sudo git clone <repository-url> /opt/greenhouse/app
sudo python3 -m venv /opt/greenhouse/venv
sudo /opt/greenhouse/venv/bin/pip install -r /opt/greenhouse/app/requirements.txt
sudo install -d -m 0750 /etc/greenhouse/certs
sudoedit /etc/greenhouse/greenhouse.env
sudo chmod 600 /etc/greenhouse/greenhouse.env
```

Install certificates under `/etc/greenhouse/certs` with permissions that allow the `greenhouse` service account to read them. Then install and enable the unit:

```bash
sudo install -D -m 0644 deploy/systemd/greenhouse.service /etc/systemd/system/greenhouse.service
sudo systemctl daemon-reload
sudo systemctl enable --now greenhouse.service
sudo systemctl status greenhouse.service
sudo systemctl is-enabled greenhouse.service
sudo journalctl -u greenhouse.service -f
```

### Calibration and behavior

| Setting                                      |                Default |
| -------------------------------------------- | ---------------------: |
| `CIRCUIT_RESISTANCE`                         |           `10000` ohms |
| `THERMISTOR_SH_A`                            |  `0.00102228469493972` |
| `THERMISTOR_SH_B`                            | `0.000253164556962025` |
| `THERMISTOR_SH_C`                            |                    `0` |
| `SOIL_DRY_VALUE` / `SOIL_WET_VALUE`          |        `0.90` / `0.50` |
| `THERMISTOR_CHANNEL` / `SOIL_SENSOR_CHANNEL` |              `0` / `1` |
| `PUMP_GPIO_PIN` / `PUMP_ACTIVE_HIGH`         |          `4` / `false` |
| `FAN_GPIO_PIN` / `FAN_ACTIVE_HIGH`           |          `27` / `true` |

Validate calibration against the assembled sensors. Soil percentage is relative to the configured dry and wet ADC points, not volumetric water content.

- Soil below 25%: pump 3 seconds. Soil from 25% to below 50%: pump 1 second. At 50% or above: no watering.
- A pump request below 50% soil moisture is suppressed during the 60-second cooldown.
- Below 24 C: fan off. From 24 C to below 28 C: fan 2 seconds. At 28 C or above: fan 3 seconds.
- `TEMP_HIGH` raises at 27 C and clears at 25 C. `SOIL_LOW` raises below 25% and clears at 30%. Alarm events are published when state changes.

### API and tests

`POST /pump` requires `X-API-Key`: invalid or missing keys receive HTTP 401; a valid request returns HTTP 202. The API binds to `127.0.0.1` by default.

```bash
curl -i -X POST -H "X-API-Key: $API_KEY" http://127.0.0.1:8080/pump
```

Run tests with:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Tests use simulated sensors and actuators; they do not prove the physical hardware works.

## Screenshots of working features

![Greenhouse prototype](images/final.jpg)

Add dated evidence of actual sensor readings, relay/pump/fan operation, and API responses after testing. Redact keys and certificates. The following dashboard image is a mockup, not live telemetry:

![Grafana dashboard mockup](images/Grafana%20Dashboard%20Mock%20Up.png)

## Troubleshooting and limitations

- Sensor readings stuck at 0 or 1: check SPI, MCP3008 power/ground, channels, and sensor wiring.
- Inaccurate readings: compare temperature to a known reference and recalibrate using measured dry/wet soil ADC values.
- HTTP 401: check the configured `X-API-Key`.
- Service or MQTT failure: inspect `sudo journalctl -u greenhouse.service -b --no-pager`, environment settings, and certificate paths.
- Hardware calibration, relay operation, mounting, AWS IoT setup, and a live Grafana dashboard require physical or external verification.

## License, credits, and codebase

- **Codebase:** `edge/greenhouse/` contains the Pi package; `deploy/systemd/` the service; `tests/` the automated tests.
- **Credits:** CodeDexx contributed the original sensor calibration formulas and constants. JustinBouffard integrated and tested the Pi package. Calibration defaults are based on IoT2 Labs 2 and 3.
- **License:** No `LICENSE` file is currently included. Add the selected license before redistribution.
- **External assets:** Credit third-party images and code with their sources and licenses.

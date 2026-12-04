# Smart Greenhouse

## Introduction

<<<<<<< HEAD
This project uses Python 3.11+ on a Raspberry Pi to read soil moisture and temperature, automatically operate a water pump and fan, publish telemetry to AWS IoT Core, and expose a local API for manual pump control.
=======
The Smart Greenhouse uses a Raspberry Pi to measure temperature and soil moisture, control a water pump and fan, publish readings to AWS IoT Core over MQTT, and provide an authenticated local API for manual watering. This README is the repository's main installation, implementation, and reporting guide.
>>>>>>> origin/develop

## Documentation and reporting (GitHub-first)

- Set the repository to the visibility required by the course. Invite the instructor as a repository collaborator from day one and confirm the invitation is accepted.
- Use Git Flow: `main` for stable releases, `develop` for integration, and `feature/*` branches for work.
- Merge feature work into `develop` only through pull requests approved by a teammate. Do not push directly to `develop`.
- Every teammate should make meaningful, attributable contributions. Describe the work in commits and review the author and date shown in each PR.
- Keep setup instructions, implementation notes, test evidence, screenshots, troubleshooting, and credits in this README and its referenced repository images. Do not create a separate documentation folder.

## Solution Overview

The Pi samples the sensors every five seconds, converts their analog readings into temperature and relative soil-moisture percentage, applies watering and fan rules, controls relays, logs action reasons, and publishes telemetry to MQTT.

![Smart Greenhouse architecture](images/Architecture%20diagram.png)

## Components

### Hardware

| Image | Component | Purpose |
|---|---|---|
| <img src="images/rpi.jpg" alt="Raspberry Pi" width="100"> | Raspberry Pi 5 (4 GB) | Runs the edge controller |
| <img src="images/mcp3008.jpg" alt="MCP3008 ADC" width="100"> | MCP3008 ADC | Converts the analog sensor outputs |
| <img src="images/thermistor.webp" alt="Thermistor module" width="100"> | Thermistor module | Measures temperature |
| <img src="images/soil-moisture-sensor.jpg" alt="Soil-moisture sensor" width="100"> | Soil-moisture sensor | Measures soil moisture |
| <img src="images/relay-module.webp" alt="Relay module" width="100"> | 5 V relay module | Switches the pump and fan |
| <img src="images/water-pump.jpg" alt="Water pump" width="100"> | 5 V water pump | Delivers water |
| <img src="images/container-water.jpg" alt="Water container" width="100"> | Water container and reservoir | Supplies water to the pump |
| <img src="images/tube.jpg" alt="Plastic tube" width="100"> | Plastic tube | Carries water to the plant |
| <img src="images/fan-palm.jpg" alt="DC fan" width="100"> | DC fan | Ventilates the greenhouse |
| <img src="images/dc-motor.jpg" alt="DC motor" width="100"> | 5 V DC motor | Project motor component |
| <img src="images/container-soil.jpg" alt="Soil container" width="100"> | Soil container | Holds the plant and soil |
| <img src="images/soil.jpg" alt="Soil" width="100"> | Soil and plant | Growing medium |

### Wiring

The controller uses BCM GPIO numbering. Confirm the module pin labels and wiring before applying power.

| Signal | Connection |
|---|---|
| MCP3008 VDD and VREF | 3.3 V |
| MCP3008 AGND and DGND | Ground |
| MCP3008 CLK, DOUT, DIN, CS | SPI SCLK (GPIO11), MISO (GPIO9), MOSI (GPIO10), CE0 (GPIO8) |
| Thermistor analog output | MCP3008 channel 0 |
| Soil-moisture analog output | MCP3008 channel 1 |
| Pump relay input | GPIO4 (active low) |
| Fan relay input | GPIO27 (active high) |

Use an appropriate external supply for the pump and fan; never power a motor from a Pi GPIO pin. Keep electronics above the reservoir, use strain relief and drip loops, and keep water away from electrical connections.

### Software, services, and accounts

- Raspberry Pi OS and the `greenhouse` Linux service account.
- The `edge/greenhouse/` Python package, using GPIO Zero, FastAPI, and Uvicorn.
- `greenhouse.service`, which runs the controller at boot under systemd.
- An AWS account with IoT Core configured if MQTT telemetry is required. Install its certificates securely on the Pi.
- A GitHub account and repository for source code, issues, and pull requests. Give the instructor collaborator access as required above.
- Grafana is not provisioned by this repository. The included Grafana image is a design mockup, not a live dashboard.

## Implementation

### Sensor calibration and control rules

The default thermistor values follow the project's IoT2 Lab 2 calibration, and the soil endpoints follow Lab 3. Validate them against the assembled sensors; do not treat defaults as measured hardware results.

| Environment setting | Default | Meaning |
|---|---:|---|
<<<<<<< HEAD
| `CIRCUIT_RESISTANCE` | `10000` ohms | Thermistor voltage-divider resistor |
| `THERMISTOR_SH_A` | `0.00102228469493972` | Steinhart-Hart coefficient A |
| `THERMISTOR_SH_B` | `0.000253164556962025` | Steinhart-Hart coefficient B |
| `THERMISTOR_SH_C` | `0` | Steinhart-Hart coefficient C |
| `SOIL_DRY_VALUE` | `0.90` | ADC reading at the dry calibration point (0%) |
| `SOIL_WET_VALUE` | `0.50` | ADC reading at the wet calibration point (100%) |

The default thermistor coefficients preserve the previous 10 kOhm, beta-3950 curve (with C=0). For a calibrated Steinhart-Hart curve, set A, B, and C from the thermistor datasheet or calibration; these defaults do not correct wiring or sensor issues.

### 4.2 Decision rules

The controller uses the section 4 thresholds:
=======
| `CIRCUIT_RESISTANCE` | `10000` ohms | Thermistor divider resistor |
| `NOMINAL_TEMPERATURE_K` | `298.15` K | Thermistor reference temperature (25 C) |
| `NOMINAL_RESISTANCE` | `10000` ohms | Thermistor resistance at reference temperature |
| `THERMISTOR_BETA` | `3950` | Thermistor beta constant |
| `SOIL_DRY_VALUE` | `0.90` | Dry calibration point (0%) |
| `SOIL_WET_VALUE` | `0.50` | Wet calibration point (100%) |

Soil moisture is a percentage relative to the configured dry and wet ADC points, not a laboratory measurement of volumetric water content.
>>>>>>> origin/develop

| Input | Condition | Action |
|---|---|---|
| Soil moisture | Below 25% | Pump for 3 seconds |
<<<<<<< HEAD
| Soil moisture | At least 25% and below 50% | Pump for 1 second |
| Soil moisture | 50% and above | Do not water; stop the pump |
| Pump | Within the 60-second cooldown after watering while soil is below 50% | Do not water (`COOLDOWN`) |
| Temperature | Below 24 C | Fan off |
| Temperature | At least 24 C and below 28 C | Fan for 2 seconds |
| Temperature | 28 C and above | Fan for 3 seconds |

Soil at exactly 25% receives the 1-second action; exactly 50% does not water. Temperature at exactly 24 C receives the 2-second fan action; exactly 28 C receives the 3-second action. The assignment's detailed decision table is used for these boundary cases. Alarm transitions (`TEMP_HIGH` and `SOIL_LOW`) are included as `alarm_events` in telemetry and logged only when their state changes.
=======
| Soil moisture | Strictly between 25% and 50% | Pump for 1 second |
| Soil moisture | Exactly 25% or 50%, or above | Do not water |
| Pump cooldown | Less than 60 seconds since watering | Do not water (`COOLDOWN`) |
| Temperature | Below 24 C | Fan off |
| Temperature | Strictly between 24 C and 28 C | Fan for 2 seconds |
| Temperature | Exactly 24 C or at/above 28 C | Fan for 3 seconds |

The service publishes readings and decision reasons. The actuator runner logs each on/off action and its reason.
>>>>>>> origin/develop

### Install and run on the Pi

1. Enable SPI on Raspberry Pi OS and connect the hardware using the wiring table.
2. Clone the repository and create the Python environment:

   ```bash
   git clone <repository-url> greenhouse
   cd greenhouse
   python3 -m venv .venv
   . .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Configure runtime values in the environment. For a manual run, export them in the shell; for systemd, put them in `/etc/greenhouse/greenhouse.env`. Keep real keys and certificates out of Git.

   ```text
   DEVICE_ID=device_01
   TOPIC=grafana/sensor_data
   AWS_HOST=<your AWS IoT endpoint>
   AWS_PORT=8883
   AWS_ROOT_CA=/etc/greenhouse/certs/rootCA.pem
   AWS_CLIENT_CERT=/etc/greenhouse/certs/device.crt
   AWS_PRIVATE_KEY=/etc/greenhouse/certs/device.key
   API_KEY=<generate a unique random key>
   API_HOST=127.0.0.1
   API_PORT=8080
   ```

   `AWS_HOST` and `API_KEY` are required. Additional calibration and threshold settings are defined in `edge/greenhouse/settings.py`.

4. Run manually from the repository root:

   ```bash
   python -m edge.greenhouse
   ```

5. To install the boot service, prepare the service account, application, virtual environment, and settings:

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

   Install AWS certificate files under `/etc/greenhouse/certs` with permissions that allow the `greenhouse` service account to read them. Then install and enable the unit:

   ```bash
   sudo install -D -m 0644 deploy/systemd/greenhouse.service /etc/systemd/system/greenhouse.service
   sudo systemctl daemon-reload
   sudo systemctl enable --now greenhouse.service
   sudo systemctl status greenhouse.service
   sudo journalctl -u greenhouse.service -f
   ```

   The unit runs as the `greenhouse` user, expects `/etc/greenhouse/greenhouse.env`, and starts after network availability. Check that it is enabled after reboot with `sudo systemctl is-enabled greenhouse.service`. Keep the environment file and private key readable only by the required account.

### REST API

`POST /pump` requires the `X-API-Key` header. Missing or invalid keys return HTTP 401; a valid request returns HTTP 202 and runs the configured pump duration. The default API bind address is loopback.

```bash
<<<<<<< HEAD
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
```

Set the runtime environment variables before starting the controller. At minimum, set `AWS_HOST` and `API_KEY`. Do not put keys or certificates in the repository. The certificate variables below are paths to files installed securely on the Pi.

```text
DEVICE_ID=device_01
TOPIC=grafana/sensor_data
AWS_HOST=<your AWS IoT endpoint>
AWS_PORT=8883
AWS_ROOT_CA=/etc/greenhouse/certs/rootCA.pem
AWS_CLIENT_CERT=/etc/greenhouse/certs/device.crt
AWS_PRIVATE_KEY=/etc/greenhouse/certs/device.key
API_KEY=<generate a unique random key>
API_HOST=127.0.0.1
API_PORT=8080
```

Optional thresholds, calibration, MCP3008 channels, GPIO pins, and relay polarity are configurable through environment variables; defaults are defined in `edge/greenhouse/settings.py`. The pump defaults to BCM GPIO4 active-low, and the fan defaults to BCM GPIO27 active-high. Alarm defaults are `TEMP_HIGH` raised at 27 C and cleared at 25 C, and `SOIL_LOW` raised below 25% and cleared at 30%. Do not commit the environment file or certificate files.

Hardware overrides include `THERMISTOR_CHANNEL`, `SOIL_SENSOR_CHANNEL`, `PUMP_GPIO_PIN`, `PUMP_ACTIVE_HIGH`, `FAN_GPIO_PIN`, and `FAN_ACTIVE_HIGH`. Alarm thresholds can be overridden with `TEMP_HIGH_RAISE_C`, `TEMP_HIGH_CLEAR_C`, `SOIL_LOW_RAISE_PCT`, and `SOIL_LOW_CLEAR_PCT`.

Run the controller manually from the repository root:

```bash
python -m edge.greenhouse
```

### 4.4 Run at boot with systemd

The unit file is `deploy/systemd/greenhouse.service`. It expects the application at `/opt/greenhouse/app`, a virtual environment at `/opt/greenhouse/venv`, and settings in `/etc/greenhouse/greenhouse.env`. Install the repository at that path and create the service account before enabling the unit:

```bash
sudo useradd --system --create-home --groups gpio greenhouse
sudo install -d -o greenhouse -g greenhouse /opt/greenhouse
sudo git clone <repository-url> /opt/greenhouse/app
sudo python3 -m venv /opt/greenhouse/venv
sudo /opt/greenhouse/venv/bin/pip install -r /opt/greenhouse/app/requirements.txt
sudo install -d -m 0750 /etc/greenhouse/certs
sudoedit /etc/greenhouse/greenhouse.env
sudo chmod 600 /etc/greenhouse/greenhouse.env
sudo install -D -m 0644 deploy/systemd/greenhouse.service /etc/systemd/system/greenhouse.service
sudo systemctl daemon-reload
sudo systemctl enable --now greenhouse.service
sudo systemctl status greenhouse.service
sudo journalctl -u greenhouse.service -f
```

Install the certificate files under `/etc/greenhouse/certs` with permissions that allow the `greenhouse` service account to read them. Keep the environment file and private key readable only by the required account.

## 5. Manual Pump API

The FastAPI application provides `GET /api/v1/health` and `POST /pump`. The pump endpoint requires the `X-API-Key` header; missing or invalid keys receive HTTP 401. A valid request returns HTTP 202. The default API bind address is loopback (`127.0.0.1`); set `API_HOST=0.0.0.0` only when remote LAN clients need access, and restrict access with network firewall rules.

```bash
curl -X POST \
=======
curl -i -X POST \
>>>>>>> origin/develop
  -H "X-API-Key: $API_KEY" \
  http://127.0.0.1:8080/pump
```

### Tests

Install the development dependencies and run the test suite:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

The tests cover conversions, control decisions, cooldown, actuator timing/logging, settings, service readings, and API authentication. They use simulated hardware and do not replace physical testing.

## Screenshots of working features

The following is a photo of the greenhouse prototype; it documents the assembly but does not by itself prove that sensors or actuators work.

![Greenhouse prototype](images/final.jpg)

Add dated screenshots or photos of actual sensor readings, successful relay/pump/fan tests, and API responses after testing. Redact API keys and certificates. `images/Grafana Dashboard Mock Up.png` is only a mockup and must not be presented as a live dashboard screenshot.

![Grafana dashboard design mockup (not live telemetry)](images/Grafana%20Dashboard%20Mock%20Up.png)

## Troubleshooting and known limitations

- **Sensor readings stay at 0 or 1:** Check SPI is enabled, MCP3008 power/reference and ground, channel wiring, and sensor connections.
- **Temperature is consistently inaccurate:** Compare with a known thermometer and validate the thermistor divider and calibration values.
- **Soil percentage is inaccurate:** Record stable ADC values at dry and wet calibration points, then update `SOIL_DRY_VALUE` and `SOIL_WET_VALUE`.
- **API returns 401:** Check that the request has the exact configured `X-API-Key`; never print or commit the key.
- **Service fails to start or MQTT does not connect:** Check `sudo journalctl -u greenhouse.service -b --no-pager`, the environment file, AWS endpoint, and certificate paths/permissions.
- **Pump is skipped:** `COOLDOWN` means the 60-second cooldown is active; `ACTUATOR_BUSY` means an actuator action is still running.
- Software tests use mocks. Real sensor calibration, relay switching, water flow, mounting, and boot behavior must be tested on the assembled Pi.
- AWS IoT credentials/certificates and a live Grafana dashboard are external setup; this repository includes neither secret files nor dashboard provisioning.

## License, Credits, and Codebase

- **Codebase:** `edge/greenhouse/` contains the Pi package; `deploy/systemd/` contains the boot service; `tests/` contains automated tests.
- **Credits:** CodeDexx contributed the original sensor calibration formulas and constants. JustinBouffard integrated and tested the Pi package. The default calibration starting points are based on IoT2 Labs 2 and 3.
- **License:** No `LICENSE` file is currently included. Add the chosen license before redistributing the project.
- **External assets:** Add the source and license for any third-party images or code before distribution.

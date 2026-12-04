# Smart Greenhouse

## 1. Introduction

This project uses Python 3.11+ on a Raspberry Pi to read soil moisture and temperature, automatically operate a water pump and fan, publish telemetry to AWS IoT Core, and expose a local API for manual pump control.

## 2. Solution Overview

The edge controller samples the sensors every five seconds, applies the watering and fan rules below, logs each actuator action with its reason, and publishes the reading and decisions to MQTT.

### 2.1 Architecture

<img src="images/Architecture diagram.png" alt="Project architecture" width="600" height="400">

## 3. Components and Wiring

### 3.1 Hardware inventory

| Picture | Component | Purpose |
|---|---|---|
| <img src="images/rpi.jpg" alt="Raspberry Pi" width="120"> | Raspberry Pi 5 (4 GB) | Runs the edge controller |
| <img src="images/mcp3008.jpg" alt="MCP3008 ADC" width="120"> | MCP3008 ADC | Converts the analog sensor outputs |
| <img src="images/thermistor.webp" alt="Thermistor module" width="120"> | Thermistor module | Measures temperature |
| <img src="images/soil-moisture-sensor.jpg" alt="Soil moisture sensor" width="120"> | Soil-moisture sensor | Measures soil moisture |
| <img src="images/relay-module.webp" alt="Relay module" width="120"> | 5 V relay module | Switches the pump and fan |
| <img src="images/water-pump.jpg" alt="Water pump" width="120"> | 5 V water pump | Waters the plant |
| <img src="images/container-water.jpg" alt="Water container" width="120"> | Water container and tubing | Supplies water to the plant |
| <img src="images/fan-palm.jpg" alt="DC fan" width="120"> | DC fan | Ventilates the greenhouse |
| <img src="images/dc-motor.jpg" alt="DC motor" width="120"> | 5 V DC motor | Project motor component |
| <img src="images/container-soil.jpg" alt="Soil container" width="120"> | Soil container | Holds the plant and soil |
| <img src="images/soil.jpg" alt="Soil" width="120"> | Soil | Plant growing medium |
| <img src="images/tube.jpg" alt="Plastic tube" width="120"> | Plastic tube | Carries water from the reservoir |

### 3.2 Wiring reference

The controller uses BCM GPIO numbering. Confirm these connections against the assembled unit and the pin labels on your modules before applying power.

| Signal | Raspberry Pi / controller connection |
|---|---|
| MCP3008 VDD and VREF | 3.3 V |
| MCP3008 AGND and DGND | Ground |
| MCP3008 CLK, DOUT, DIN, CS | SPI SCLK (GPIO11), MISO (GPIO9), MOSI (GPIO10), CE0 (GPIO8) |
| Thermistor analog output | MCP3008 channel 0 |
| Soil-moisture analog output | MCP3008 channel 1 |
| Pump relay input | GPIO4 (active low) |
| Fan relay input | GPIO27 (active high) |

Use the relay module and an appropriate external supply for the pump/fan loads; do not power a motor or pump from a Pi GPIO pin. Keep the electronics above the reservoir, provide strain relief, and route cables toward water with drip loops. Physical mounting and relay operation still need to be checked on the actual greenhouse.

## 4. Raspberry Pi Software

### 4.1 Sensor calibration

The defaults are based on the IoT2 Lab 2 and Lab 3 calibration:

| Setting | Default | Meaning |
|---|---:|---|
| `CIRCUIT_RESISTANCE` | `10000` ohms | Thermistor voltage-divider resistor |
| `THERMISTOR_SH_A` | `0.00102228469493972` | Steinhart-Hart coefficient A |
| `THERMISTOR_SH_B` | `0.000253164556962025` | Steinhart-Hart coefficient B |
| `THERMISTOR_SH_C` | `0` | Steinhart-Hart coefficient C |
| `SOIL_DRY_VALUE` | `0.90` | ADC reading at the dry calibration point (0%) |
| `SOIL_WET_VALUE` | `0.50` | ADC reading at the wet calibration point (100%) |

The default thermistor coefficients preserve the previous 10 kOhm, beta-3950 curve (with C=0). For a calibrated Steinhart-Hart curve, set A, B, and C from the thermistor datasheet or calibration; these defaults do not correct wiring or sensor issues.

### 4.2 Decision rules

The controller uses the section 4 thresholds:

| Input | Condition | Action |
|---|---|---|
| Soil moisture | Below 25% | Pump for 3 seconds |
| Soil moisture | At least 25% and below 50% | Pump for 1 second |
| Soil moisture | 50% and above | Do not water; stop the pump |
| Pump | Within the 60-second cooldown after watering while soil is below 50% | Do not water (`COOLDOWN`) |
| Temperature | Below 24 C | Fan off |
| Temperature | At least 24 C and below 28 C | Fan for 2 seconds |
| Temperature | 28 C and above | Fan for 3 seconds |

Soil at exactly 25% receives the 1-second action; exactly 50% does not water. Temperature at exactly 24 C receives the 2-second fan action; exactly 28 C receives the 3-second action. The assignment's detailed decision table is used for these boundary cases. Alarm transitions (`TEMP_HIGH` and `SOIL_LOW`) are included as `alarm_events` in telemetry and logged only when their state changes.

### 4.3 Install and run

On the Raspberry Pi, clone the repository, create a virtual environment, and install the dependencies:

```bash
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
  -H "X-API-Key: $API_KEY" \
  http://127.0.0.1:8080/pump
```

Run the API and control-logic tests with:

```bash
python -m pytest -q
```

## 6. Hardware Validation and Limitations

Software tests use mocked sensors and actuators. They do not prove that the real sensors are calibrated, relays switch correctly, or components are securely mounted. Complete these checks on the Pi and greenhouse before enabling automatic control:

- [ ] Secure the Pi, ADC, and relay module in a closed enclosure above the reservoir and tray.
- [ ] Add strain relief to cables crossing enclosure walls and drip loops to cables routed toward water.
- [ ] Position the soil probe to its marked line and the temperature sensor at plant height, away from direct fan airflow and sunlight.
- [ ] Record dry/wet soil readings and compare temperature against a known reference; confirm the calibration values above on the assembled unit.
- [ ] Test pump and fan switching through the relays; verify the pump has water available and both actuators turn off after their durations.
- [ ] Test cooldown behavior and confirm the Pi logs the decision reasons.
- [ ] Test `POST /pump` with a valid key and without a key on the Pi; verify the missing-key request returns 401 without operating the pump.
- [ ] Add photos and observed results to the project report or PR before marking hardware validation complete.

The Grafana image below is a mock-up; dashboard/cloud provisioning and a live end-to-end demonstration are separate project tasks.

<img src="images/Grafana Dashboard Mock Up.png" alt="Grafana dashboard mock-up" width="600" height="400">

<img src="images/final.jpg" alt="Greenhouse project final result" width="600" height="400">

## 7. License and Credits

Project hardware and software sources are documented in the repository. Add license and external-asset credits before distribution.

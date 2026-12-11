# Smart Greenhouse

## Introduction

A Raspberry Pi measures temperature and soil moisture, controls a water pump and fan, publishes telemetry to AWS IoT Core over MQTT, and provides an authenticated API for manual watering. The README is the project's main documentation and reporting source.

## GitHub-first workflow

- Set repository visibility according to course requirements and invite the instructor as a collaborator from day one.
- Use Git Flow: `main` for stable releases, `develop` for integration, and `feature/*` for work.
- Merge feature work to `develop` through pull requests approved by a teammate. Do not push directly to `develop`.
- For the D3 release, merge the release work to `main` through a `release/*` pull request and tag the accepted release commit `D3`.
- Every teammate should make meaningful, attributable contributions.

## Solution Overview

The controller samples sensors every five seconds, converts readings to temperature and relative soil moisture, applies the control rules, logs decisions, and publishes MQTT telemetry.

![Greenhouse architecture](images/Architecture%20diagram.png)

## Components

### Estimated hardware inventory

Planning estimates only; prices are approximate Canadian dollars and are not
receipts. Replace them with actual purchase prices before submitting.

| Item | Quantity | Estimated CAD | Notes |
|---|---:|---:|---|
| Raspberry Pi 5 (4 GB) | 1 | $90–$120 | Controller |
| microSD card and power supply for Pi | 1 each | $25–$45 | Use a supply rated for the Pi |
| MCP3008 ADC and breadboard/jumper wires | 1 each | $10–$25 | Analog input and prototyping |
| Thermistor module | 1 | $5–$15 | Temperature input |
| Soil-moisture probe | 1 | $5–$15 | Relative wetness; calibrate in the assembled soil |
| 5 V relay module | 1 | $8–$15 | Switches externally powered loads |
| Water pump and tubing | 1 each | $11–$23 | Pump supply must match its rating |
| DC fan | 1 | $5–$15 | Fan supply must match its rating |
| Separate 5 V DC motor (if used) | 1 | $5–$15 | Include only if distinct from the fan and pump |
| Motor power adapter(s) | 1–2 | $10–$30 | Sized for motor startup current |
| Enclosure, reservoir, soil/plant, mounting | 1 set | $15–$45 | Reused/recycled materials may reduce cost |

Estimated total: **$189–$363 CAD**, including a separate motor; subtract
$5–$15 if the listed DC motor is not a separate component.
Record actual prices and any additional items used for the final build.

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
| MCP3008 VDD (16), VREF (15) | Pi 3.3 V, physical pin 1 or 17 |
| MCP3008 AGND (14), DGND (9) | Pi ground, e.g. physical pin 6 |
| MCP3008 CLK (13) | Pi GPIO11/SCLK, physical pin 23 |
| MCP3008 DOUT (12) | Pi GPIO9/MISO, physical pin 21 |
| MCP3008 DIN (11) | Pi GPIO10/MOSI, physical pin 19 |
| MCP3008 CS/SHDN (10) | Pi GPIO8/CE0, physical pin 24 |
| Thermistor analog output | MCP3008 CH0, pin 1 |
| Soil sensor analog output | MCP3008 CH1, pin 2 |
| Pump relay control input | Pi GPIO4, physical pin 7; active low |
| Fan relay control input | Pi GPIO27, physical pin 13; active high |

The MCP3008 numbers above are **DIP chip pins**, not Pi header pins. Enable SPI.
Power compatible sensor modules as specified by their manufacturers, connect their
grounds to Pi ground, and ensure their analog outputs never exceed the MCP3008
3.3 V supply. Check the actual module pin labels; don't assume wire colors.

The fan does **not** connect to GPIO27 directly: GPIO27 drives the fan relay
input. GPIO4 similarly drives the pump relay input. Use relay inputs confirmed
compatible with 3.3 V GPIO and the configured active-high/low behavior; a 5 V
input that drives the GPIO above 3.3 V needs a suitable interface. Connect relay
logic power and ground according to the board manufacturer's instructions.
With power disconnected, for each motor connect its external supply positive to
that relay's COM, NO to the motor positive, and motor negative to the external
supply negative; use a supply and relay rated for the motor's startup current,
and appropriate motor suppression. Do not power motors from Pi GPIO or the Pi
3.3 V rail. Check polarity and relay behavior before connecting the motors.
Keep electronics above the reservoir and protect wiring from water.

### Software, services, and accounts

- Raspberry Pi OS, Python 3.11+, and the `greenhouse` Linux service account.
- `edge/greenhouse/` Python package; GPIO Zero, FastAPI, and Uvicorn.
- `greenhouse.service` systemd unit.
- AWS account and IoT Core endpoint/certificates for MQTT telemetry.
- GitHub repository for source code and pull requests; instructor collaborator access is required.
- The CloudFormation template provisions a Grafana EC2 instance.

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
DEVICE_ID=device_01
TOPIC=greenHouse
AWS_PORT=8883
API_HOST=127.0.0.1
API_PORT=8080
```

Run manually with `python -m edge.greenhouse`. Optional sensor, GPIO, alarm, and threshold settings are in `edge/greenhouse/settings.py`.
These are environment variables: `config-demo.py` is an example, not read by
the service.
For the supplied setup, use the provided endpoint and certificate file paths in
the corresponding variables. The MQTT client ID is always `DEVICE_ID`, not the
old `CLIENT_ID`; this publishes to `greenHouse/device_01/telemetry`.
`greenHouse/+/telemetry` is the subscriber filter, not a publish topic; `+`
matches the device-ID segment. MQTT topics are case-sensitive. The device
certificate policy and IoT rules must use the same topic root.

The installed systemd unit defaults to `/etc/greenhouse/greenhouse.env`. To
use a `greenhouse.env` in the repository root instead, keep it private
(`chmod 600 greenhouse.env`) and add a local override with
`sudo systemctl edit greenhouse.service`:

```ini
[Service]
EnvironmentFile=
EnvironmentFile=/absolute/path/to/Smart-Greenhouse/greenhouse.env
```

Replace the example path with the actual absolute path, then run
`sudo systemctl daemon-reload`. The file is Git-ignored but contains an API key:
do not force-add or share it. The override takes effect on the next service start.

For systemd, install the app and environment:

```bash
getent passwd greenhouse || sudo useradd --system --create-home --groups gpio,spi greenhouse
sudo install -d -o greenhouse -g greenhouse /opt/greenhouse
sudo git clone <repository-url> /opt/greenhouse/app
sudo python3 -m venv --system-site-packages /opt/greenhouse/venv
sudo /opt/greenhouse/venv/bin/pip install -r /opt/greenhouse/app/requirements.txt
sudo install -d -m 0750 /etc/greenhouse/certs
sudoedit /etc/greenhouse/greenhouse.env
sudo chmod 600 /etc/greenhouse/greenhouse.env
```

The system-site packages provide Raspberry Pi OS's GPIO/SPI backends (including
`lgpio` on a Pi 5); ensure they are installed on the Pi. The service uses a
private writable runtime directory for `lgpio` notification pipes.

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

For the currently tested Pi, the ignored local `greenhouse.env` contains
`THERMISTOR_SH_A=0.0008512041972579985`,
`SOIL_DRY_VALUE=0.9975562072`, and `SOIL_WET_VALUE=0.1612903226`. These are
provisional field values, not the defaults above: the thermistor coefficient
was adjusted at one point (reported 6°C against a 20°C classroom reference),
and the replacement moisture probe was measured in air (median 1020.5/1023)
and water (median 165/1023). Its air reading varied between 1007 and 1023.
The moisture scale is therefore only relative; calibrate in dry and saturated
soil before using it as a soil-moisture percentage. These measurements do not
prove accuracy across a temperature range or soil types.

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

## Cloud deployment and verification

The self-contained [CloudFormation template](greenhouse-stack.yaml) contains
the Glue script, IoT SQL, Athena named queries and Grafana bootstrap/provisioning
configuration. The independently readable [Glue script](cloud/curate_telemetry.py)
matches the embedded version; [Athena SQL](cloud/athena.sql) contains the repair
and hourly queries. [Grafana datasource configuration](cloud/grafana-datasources.yaml.template)
is a reference copy: CloudFormation substitutions and bootstrap-injected PEMs
make it usable on the instance. Changes to either copy must also be made in the
template.

1. In AWS CloudFormation, create a stack using `greenhouse-stack.yaml` in the
   desired region. Enter the printed `DeviceId` (for this unit `device_01`),
   a unique non-default Grafana admin password (at least 12 characters), and
   your public IP `/32` for `GrafanaCidr`. Leave `TopicRoot` as `greenHouse`
   for this device. The device publishes to `greenHouse/device_01/telemetry`;
   Grafana subscribes to the separate realtime topic.
   A default VPC, an EC2-capable region and outbound internet access are required.
   Acknowledge IAM resource creation. Restrict SSH to your own IP or use Session
   Manager. Do not put passwords in the repository or shell history. The stack
   creates billable AWS resources. On an existing stack, review the change set
   first: this version uses generated bucket names, so updating a stack with
   explicitly named buckets may replace them and fail if the old buckets are
   not empty. Back up data and plan any migration before approving changes.
2. The stack creates a new IoT Thing and two certificates, not an attachment to
   an existing Thing. Existing resources with the same names can cause creation
   to fail; do not delete or replace them without checking ownership and data.
   Obtain the stack's device certificate and private key from the Secrets
   Manager secret named in `DeviceCertificateSecret`, install them and Amazon
   Root CA 1 on the Pi with restrictive permissions, and set their paths in the
   environment. Alternatively, explicitly attach the stack's device policy to
   the existing device certificate after verifying it belongs to this device;
   never reuse the Grafana certificate for the Pi. Remove any old permissive
   test policy from both certificates after confirming the new policies work:
   attaching a restrictive policy does not override permissions granted by an
   additional permissive one.
3. Set `AWS_HOST` to the stack's `IotEndpoint` output, start the Pi service,
   and subscribe in the IoT MQTT test client to
   `greenHouse/+/telemetry` (or the concrete topic
   `greenHouse/device_01/telemetry`). Ensure the attached device policy permits
   the concrete topic before restarting the service.
   Confirm readings and decisions approximately every five seconds and client
   ID `device_01`. The device policy permits publishing only its telemetry and
   status topics. The separate Grafana policy permits connecting as
   `device_01-grafana` and subscribing/receiving only realtime and status;
   it does not permit publishing.
4. The enabled rules `gh_device_01_raw_to_s3` and `gh_device_01_realtime`
   both use `SELECT * FROM 'greenHouse/device_01/telemetry'`. The first stores
   unique JSON objects under `raw/telemetry/year=YYYY/month=MM/day=DD/` in
   the `RawBucket` output; the second republishes to
   `greenHouse/device_01/realtime`. The `CuratedBucket` holds Parquet and the
   job script; `AthenaBucket` holds query results. All three have all four
   S3 Block Public Access settings enabled.
5. In Glue, run the job named by `GlueJobName` on demand and confirm success.
   It bookmarks raw files, deduplicates `(device_id, ts)` against existing
   curated data, and writes date-partitioned Parquet. Then select the stack's
   `AthenaWorkGroup` and `AthenaDatabase` in Athena. Run `MSCK REPAIR TABLE
   curated_telemetry` after each job to register partitions, then run the
   saved hourly query or [cloud/athena.sql](cloud/athena.sql). Verify results
   against the raw messages. Glue timestamps and date partitions use UTC.
6. The Glue scheduled trigger starts enabled on **creation**, at 05:00 UTC
   daily, i.e. midnight Montreal time in December (EST). Glue cron is UTC and
   does not adjust automatically for daylight saving time. An existing stopped
   trigger is not necessarily started by updating `StartOnCreation`: check
   `aws glue get-trigger --name gh-device_01-nightly` and, if its state is not
   `ACTIVATED`, run `aws glue start-trigger --name gh-device_01-nightly` in the
   stack region. Check Glue job run history for actual successful nightly runs.
   Enabling it now cannot produce runs for dates that have already passed.
7. Open the stack's `GrafanaUrl` from the allowed IP and sign in with the
   supplied admin password. Check both MQTT and Athena data sources and the
   installed MQTT, Athena and button plugins. EC2 creation does not guarantee
   bootstrap success: inspect `/var/log/grafana-bootstrap.log` and the Grafana
   service logs via Session Manager if needed. The URL uses HTTP; use a secure
   tunnel or add HTTPS before using it over an untrusted network.
   [Provisioning YAML](cloud/grafana-dashboard-provider.yaml) and the
   [dashboard JSON](cloud/greenhouse-dashboard.json) are included. Transfer
   both files to the EC2 instance (for example, with SSM or SCP), then install
   them there:

   ```bash
   sudo install -D -o root -g grafana -m 0640 grafana-dashboard-provider.yaml /etc/grafana/provisioning/dashboards/greenhouse.yaml
   sudo install -D -o grafana -g grafana -m 0640 greenhouse-dashboard.json /var/lib/grafana/dashboards/greenhouse-dashboard.json
   sudo systemctl restart grafana-server
   ```

   Replace `device_01` in the
   dashboard JSON when using another ID. The live panels use the MQTT
   `greenHouse/<id>/realtime` topic; history requires curated Athena data.
   Remote watering is deliberately not wired: the Pi API listens only on
   localhost and its API key must not be exposed in a dashboard. Outdoor
   temperature is also not shown because the device does not publish that
   measurement.
8. Test the `TEMP_HIGH` and `SOIL_LOW` thresholds safely. Telemetry contains
   numeric hysteresis state flags each cycle and `alarm_events` only on changes.
   CloudWatch alarms aggregate states over a minute and notify SNS on alarm/OK
   transitions; short transitions can be missed, and missing telemetry can lead
   to `INSUFFICIENT_DATA`. Confirm the optional SNS email subscription.

The images below are existing project evidence, not proof that a newly deployed
stack or a particular nightly run succeeded. In particular, the repository does
not yet include a dated screenshot of all three buckets' Block Public Access
settings or evidence of three successful nightly Glue runs. Capture fresh,
dated screenshots for the rules, policies, all bucket settings and objects,
successful Glue runs and schedule, Athena results, alarms, and Grafana once
verified; redact credentials. Do not label screenshots as live/current unless
they were captured from the deployed stack.

![IoT rules](aws_screenshots/iot-rules.png)
![IoT policies](aws_screenshots/iot-policies.png)
![Raw data](aws_screenshots/raw-final-data.png)
![Curated data](aws_screenshots/curated-finale-data.png)
![Glue job](aws_screenshots/etl-job.png)
![Athena query](aws_screenshots/athena-finale-data.png)
![Grafana EC2](aws_screenshots/grafana-ec2.png)

## Screenshots of working features

![Greenhouse prototype](images/final.jpg)

Add dated evidence of actual sensor readings, relay/pump/fan operation, and API responses after testing. Redact keys and certificates. The following dashboard image is a mockup, not live telemetry:

![Grafana dashboard mockup](images/Grafana%20Dashboard%20Mock%20Up.png)

The provisioned dashboard definition is [cloud/greenhouse-dashboard.json](cloud/greenhouse-dashboard.json);
it is a configuration file, not a screenshot of a running dashboard. The
dashboard currently has no working remote-water button and does not display
outdoor temperature because the device does not publish an outdoor sensor
reading.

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

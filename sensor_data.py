from AWSIoTPythonSDK.MQTTLib import AWSIoTMQTTClient
from gpiozero import MCP3008
from math import log
import config
import json
from datetime import datetime, timezone
from time import sleep


THERMISTOR = MCP3008(channel=0)
HUMIDITY_SENSOR = MCP3008(channel=1)

# Thermistor calibration values from Lab 2.
CIRCUIT_RESISTANCE = 10_000
NOMINAL_TEMPERATURE_K = 298.15
NOMINAL_RESISTANCE = 10_000
B = 3950

# Analog humidity calibration values from Lab 3.
DRY_VALUE = 0.90
WET_VALUE = 0.50


def read_temperature_c() -> float:
    value = THERMISTOR.value
    if not 0 < value < 1:
        raise ValueError(f"ADC reading must be between 0 and 1; received {value}")

    resistance = CIRCUIT_RESISTANCE * (1 - value) / value
    temperature_kelvin = 1 / (
        log(resistance / NOMINAL_RESISTANCE) / B
        + 1 / NOMINAL_TEMPERATURE_K
    )
    return temperature_kelvin - 273.15


def read_humidity_pct() -> float:
    value = HUMIDITY_SENSOR.value
    humidity_percent = 100 * (DRY_VALUE - value) / (DRY_VALUE - WET_VALUE)
    return max(0, min(100, humidity_percent))

# user specified callback function
def customCallback(client, userdata, message):
    print("Received a new message: ")
    print(message.payload)
    print("from topic: ")
    print(message.topic)
    print("--------------\n\n")
    
def build_reading():
    return {
        'device': config.DEVICE_ID,
        'timestamp': datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'temperature': round(read_temperature_c(), 1),
        'humidity': round(read_humidity_pct(), 1),
    }

# configure the MQTT client
myMQTTClient = AWSIoTMQTTClient(config.CLIENT_ID)
myMQTTClient.configureEndpoint(config.AWS_HOST, config.AWS_PORT)
myMQTTClient.configureCredentials(config.AWS_ROOT_CA, config.AWS_PRIVATE_KEY, config.AWS_CLIENT_CERT)
myMQTTClient.configureConnectDisconnectTimeout(config.CONN_DISCONN_TIMEOUT)
myMQTTClient.configureMQTTOperationTimeout(config.MQTT_OPER_TIMEOUT)
 
#Connect to MQTT Host
if myMQTTClient.connect():
    print('AWS connection succeeded')

# Subscribe to topic
device_topic = f"{config.TOPIC}/{config.DEVICE_ID}"
myMQTTClient.subscribe(device_topic, 1, customCallback)
sleep(2)

# Send message to host
try:
    loop_counter = 0
    while True:
        reading = build_reading()
        payload = json.dumps(reading)
        topic = device_topic
        myMQTTClient.publish(topic, payload, QoS=1)
        print(f'[{loop_counter}] -> {topic}: {payload}')
        loop_counter += 1
        sleep(2)
except KeyboardInterrupt:
    print('Stopping...')
    myMQTTClient.disconnect()
    THERMISTOR.close()
    HUMIDITY_SENSOR.close()

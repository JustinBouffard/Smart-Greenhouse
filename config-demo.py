# AWS general configuration
AWS_PORT = 8883
AWS_HOST = 'a1gx23rqycf87c-ats.iot.us-east-1.amazonaws.com'
AWS_ROOT_CA = '/home/justin/certs/aws_root.pem'
AWS_CLIENT_CERT = '/home/justin/certs/aws_client.crt'
AWS_PRIVATE_KEY = '/home/justin/certs/aws_private.key'

################## Subscribe / Publish client #################
CLIENT_ID = 'JustinBouffard_RPi'
DEVICE_ID = 'device_01'
TOPIC = 'grafana/sensor_data'
OFFLINE_QUEUE_SIZE = -1
DRAINING_FREQ = 2
CONN_DISCONN_TIMEOUT = 10
MQTT_OPER_TIMEOUT = 5

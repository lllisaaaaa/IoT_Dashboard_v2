import os
import json
import threading
import time
import uuid

import paho.mqtt.client as mqtt

from database import save_sensor_data

# MQTT 配置（支持通过环境变量覆盖）
MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "sc104/9065/get_temperature")          # 服务端订阅主题：设备上报温度
MQTT_SET_TOPIC = os.getenv("MQTT_SET_TOPIC", "sc104/9065/set_temperature")  # 服务端发布主题：下发目标温度
MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "iot-dashboard-web-") + uuid.uuid4().hex[:8]

# 备用 Broker 列表（主 Broker 连接失败时自动切换）
FALLBACK_BROKERS = [
    {"host": "broker-cn.emqx.io", "port": 1883},
    {"host": "test.mosquitto.org", "port": 1883},
]

# 保存最新温湿度
latest_temperature = None
latest_humidity = None
latest_update_time = None

# 当前目标温度（来自 Web / MQTT 下发指令）
target_temperature = None

# 线程锁，避免同时读写数据
data_lock = threading.Lock()

# 当前 MQTT 客户端
client = None

# 连接状态
_connect_state = {"event": threading.Event(), "connected": False}


def _on_connect(c, userdata, flags, rc):
    global client

    if rc == 0:
        client = c
        c.subscribe(MQTT_TOPIC)
        c.subscribe(MQTT_SET_TOPIC)
        print(f"[MQTT] Connected broker={MQTT_BROKER}:{MQTT_PORT} rc=0")
        print(f"[MQTT] Subscribed Topic: {MQTT_TOPIC}")
        print(f"[MQTT] Subscribed Topic: {MQTT_SET_TOPIC}")
        _connect_state["connected"] = True
        _connect_state["event"].set()
        # 0 表示成功，paho 据此决定是否断开
        return True

    # rc != 0 表示连接被拒绝（如未授权）
    print(f"[MQTT] Error Connection rejected rc={rc}")
    _connect_state["connected"] = False
    _connect_state["event"].set()
    return False


def on_message(c, userdata, msg):
    global latest_temperature
    global latest_humidity
    global latest_update_time
    global target_temperature

    try:
        data = json.loads(msg.payload.decode("utf-8"))

        # 处理目标温度指令（topic: sc104/9065/set_temperature）
        # 无论是 Web 发布还是 MQTTX 发布，都能同步到网页显示
        if msg.topic == MQTT_SET_TOPIC:
            print(f"[MQTT] Publish Confirmed Topic={msg.topic} Payload={msg.payload.decode('utf-8')}")
            new_target = float(data["target_temperature"])
            with data_lock:
                target_temperature = new_target
            print("收到目标温度指令:", new_target)
            return

        temp = float(data["temperature"])
        hum = float(data["humidity"])

        with data_lock:
            latest_temperature = temp
            latest_humidity = hum
            latest_update_time = time.time()

        save_sensor_data(float(latest_temperature), float(latest_humidity))

        print("收到温湿度:", temp, hum)

    except Exception as e:
        print(f"[MQTT] Error Message parse failed: {e}")


# 获取最新数据
def get_latest_data():
    with data_lock:
        return (
            latest_temperature,
            latest_humidity,
            latest_update_time
        )


# 获取最新目标温度
def get_target_temperature():
    with data_lock:
        return target_temperature


# 设置目标温度（供 Web / MQTT 指令写入）
def set_target_temperature(temp):
    global target_temperature
    with data_lock:
        target_temperature = float(temp)
    return True


# 发布目标温度
def publish_set_temperature(temp):
    global client

    # 未连接时先尝试重新建立连接（含 Broker 故障转移），再发布
    if client is None or not client.is_connected():
        print("MQTT未连接，尝试重新连接...")
        brokers = [
            (MQTT_BROKER, MQTT_PORT),
        ]
        brokers += [(b["host"], b["port"]) for b in FALLBACK_BROKERS]

        connected_ok = False

        for host, port in brokers:
            c = _start_client(host, port)
            _connect_state["event"].clear()
            _connect_state["connected"] = False
            _connect_state["event"].wait(timeout=15)

            if _connect_state["connected"]:
                client = c
                connected_ok = True
                print(f"MQTT 重连成功: {host}:{port}")
                break

            try:
                c.loop_stop()
                c.disconnect()
            except Exception:
                pass
            time.sleep(2)

        if not connected_ok:
            print("MQTT重新连接失败")
            return False

    try:
        payload = json.dumps({
            "target_temperature": float(temp)
        })

        print(f"[MQTT] Publishing Broker={MQTT_BROKER}:{MQTT_PORT} Topic={MQTT_SET_TOPIC} Payload={payload} QoS=0")
        result = client.publish(
            MQTT_SET_TOPIC,
            payload,
            qos=0
        )
        print(f"[MQTT] Publish RC={result.rc} IsPublished={result.is_published}")

        confirmed = client.wait_for_publish(timeout=5)
        print(f"[MQTT] Publish Confirmed: {confirmed}")

        if result.rc == mqtt.MQTT_ERR_SUCCESS and confirmed:
            print("目标温度发布成功:", payload)
            return True

        print("发布失败:", result.rc)
        return False

    except Exception as e:
        print(f"[MQTT] Error Publish failed: {e}")
        return False


def _start_client(host, port):
    c = mqtt.Client(client_id=MQTT_CLIENT_ID)
    c.on_connect = _on_connect
    c.on_message = on_message
    c.connect_async(host, port, keepalive=60)
    c.loop_start()
    c.reconnect_delay_set(min_delay=1, max_delay=60)
    return c


def start_mqtt():
    """依次尝试 broker，直到连接成功"""
    global client

    brokers = [
        (MQTT_BROKER, MQTT_PORT),
    ]
    brokers += [(b["host"], b["port"]) for b in FALLBACK_BROKERS]

    for host, port in brokers:
        c = _start_client(host, port)
        _connect_state["event"].clear()
        _connect_state["connected"] = False
        _connect_state["event"].wait(timeout=15)

        if _connect_state["connected"]:
            client = c
            print(f"[MQTT] Connected broker={host}:{port} rc=0")
            return c

        # 连接失败，清理该客户端并尝试下一个 broker
        try:
            c.loop_stop()
            c.disconnect()
        except Exception as e:
            print(f"[MQTT] Error cleanup broker {host}:{port}: {e}")
        time.sleep(2)

    client = None
    print("[MQTT] Error All brokers failed")
    return None


start_mqtt()

from database import init_db
from database import get_connection
from database import get_alert_settings
from database import update_alert_settings
from database import get_latest_record
from database import get_history_by_range
from database import get_statistics
from mqtt_client import get_latest_data
from mqtt_client import get_target_temperature
from mqtt_client import set_target_temperature
from mqtt_client import publish_set_temperature

from flask import jsonify
from flask import Flask, render_template, request, redirect, jsonify
import os
from datetime import datetime, timezone

app = Flask(__name__)
init_db()


@app.route("/")
def index():
    temperature, humidity, update_time = get_latest_data()

    # MQTT 暂无数据时，回退到数据库中的最新记录，保证网页可显示
    if temperature is None or humidity is None:
        record = get_latest_record()
        if record is not None:
            temperature = record["temperature"]
            humidity = record["humidity"]
            update_time = datetime.fromisoformat(
                record["created_at"]
            ).timestamp()

    if update_time:
        update_text = datetime.fromtimestamp(
            update_time,
            timezone.utc
        ).strftime("%Y-%m-%d %H:%M:%S UTC")
    else:
        update_text = "等待传感器数据"

    return render_template(
        "index.html",
        temperature=temperature,
        humidity=humidity,
        target_temperature=get_target_temperature(),
        update_time=update_text
    )


@app.route("/api/data")
def api_data():
    temperature, humidity, update_time = get_latest_data()

    # MQTT 暂无数据时，回退到数据库中的最新记录，保证网页可显示
    if temperature is None or humidity is None:
        record = get_latest_record()
        if record is not None:
            temperature = record["temperature"]
            humidity = record["humidity"]
            update_time = datetime.fromisoformat(
                record["created_at"]
            ).timestamp()

    return jsonify({
        "temperature": temperature,
        "humidity": humidity,
        "target_temperature": get_target_temperature(),
        "update_time": update_time
    })


@app.route("/set-temperature", methods=["POST"])
def set_temperature():
    target_temp = request.form.get(
        "target_temperature",
        type=float
    )

    if target_temp is not None and -20 <= target_temp <= 80:
        if publish_set_temperature(target_temp):
            set_target_temperature(target_temp)

    return redirect("/")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})

@app.route("/api/history")
def api_history():

    from database import get_history_by_range

    hours = request.args.get("hours", 24, type=int)

    # 限制查询范围
    if hours not in [1, 24, 168]:
        hours = 24

    data = get_history_by_range(hours)

    return jsonify(data)

@app.route("/api/statistics")
def api_statistics():

    from database import get_statistics

    return jsonify(get_statistics())

@app.route("/api/alert-settings", methods=["GET"])
def api_get_alert_settings():

    from database import get_alert_settings

    return jsonify(get_alert_settings())

@app.route("/api/alert-settings", methods=["POST"])
def api_update_alert_settings():

    from database import update_alert_settings

    data = request.get_json()

    try:

        min_temp = float(data["min_temperature"])
        max_temp = float(data["max_temperature"])

        min_humidity = float(data["min_humidity"])
        max_humidity = float(data["max_humidity"])

        if min_temp >= max_temp:
            return jsonify({
                "success": False,
                "message": "温度下限必须小于温度上限"
            }), 400

        if min_humidity >= max_humidity:
            return jsonify({
                "success": False,
                "message": "湿度下限必须小于湿度上限"
            }), 400

        if not (-40 <= min_temp < max_temp <= 80):
            return jsonify({
                "success": False,
                "message": "温度阈值超出允许范围"
            }), 400

        if not (0 <= min_humidity < max_humidity <= 100):
            return jsonify({
                "success": False,
                "message": "湿度阈值超出允许范围"
            }), 400

        update_alert_settings(
            min_temp,
            max_temp,
            min_humidity,
            max_humidity
        )

        return jsonify({
            "success": True,
            "message": "阈值设置成功"
        })

    except (KeyError, TypeError, ValueError):
        return jsonify({
            "success": False,
            "message": "请输入有效的数值"
        }), 400

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    app.run(
        host="0.0.0.0",
        port=port,
        debug=False
    )
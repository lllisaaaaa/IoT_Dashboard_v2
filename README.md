# IoT 智能温湿度监测系统

基于 ESP32-S3 + DHT11 + MQTT 的物联网移动端温湿度监测项目。

## 功能

- 实时监控设备上报的温度与湿度（MQTT 订阅 `sc104/9065/get_temperature`）
- Web 端实时刷新展示当前温度 / 湿度 / 设定目标温度
- 历史数据图表（最近 1 小时 / 24 小时 / 7 天）
- 数据统计（最高 / 最低 / 平均温湿度）
- 环境预警设置（温度与湿度阈值）
- SQLite 数据持久化
- 断线自动重连（MQTT 客户端）

## 架构

```
DHT11 传感器
    │
ESP32-S3 (MicroPython)
    │ MQTT 发布: sc104/9065/get_temperature  {"temperature": 28, "humidity": 45}
    │ MQTT 订阅: sc104/9065/set_temperature  {"target_temperature": 22.0}
    ▼
MQTT Broker (broker.emqx.io)
    │
Flask Server (本项目)
    │ /            - 仪表盘页面
    │ /api/data    - 实时数据 JSON
    │ /api/history- 历史数据
    │ /api/statistics - 统计
    │ /api/alert-settings - 预警阈值
    │ /set-temperature - 下发目标温度
```

## API

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/` | 返回监测仪表盘页面 |
| GET | `/api/data` | 返回实时数据：`{"temperature": 28, "humidity": 45, "target_temperature": 22.0, "update_time": 1730000000}` |
| GET | `/api/history?hours=24` | 返回最近 N 小时的历史数据（hours: 1/24/168） |
| GET | `/api/statistics` | 返回温湿度统计 |
| GET | `/api/alert-settings` | 获取预警阈值 |
| POST | `/api/alert-settings` | 设置预警阈值（JSON body） |
| POST | `/set-temperature` | 表单参数 `target_temperature`，下发目标温度 |
| GET | `/health` | 健康检查 |

## 部署到 Render

1. 将本项目代码上传到 GitHub 仓库
2. Render 新建 Web Service，连接 GitHub 仓库
3. 配置：
   - Environment: Python
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `gunicorn app:app`
   - Port: 自动注入（环境变量 `PORT`）
4. 部署后访问

## 运行

```bash
pip install -r requirements.txt
python app.py
```

访问 http://localhost:5000

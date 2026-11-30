1. 确保代码已上传到 GitHub
2. Render 需要从 GitHub 仓库中拉取代码。请确保你的代码已经推送到 GitHub，并且仓库是公开的或你已授权 Render 访问私有仓库。
3. 登录 Render。
4. 点击 "New +" 按钮，选择 "Web Service"。
5. 连接你的 GitHub 账户，并选择你的代码仓库。
6. 配置 Render 服务：
   - Name: 输入服务的名称，例如 iot-dashboard。
   - Environment: 选择 Python。
   - Build Command: 使用以下命令安装依赖：
     ```
     pip install -r requirements.txt
     ```
   - Start Command: 使用以下命令启动 Flask 应用：
     ```
     gunicorn app:app
     ```
   - Port: Render 会自动注入环境变量 PORT，无需手动配置。

7. 健康检查：Render 探测 `/health` 接口，返回 `{"status": "ok"}` 即视为服务正常。

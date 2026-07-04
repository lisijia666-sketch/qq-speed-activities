# QQ飞车活动中心 - Windows 服务器部署指南

## 目录结构

```
D:\errew\
├── app.py                  # Flask 应用 + 定时刷新
├── qq_speed_scraper.py     # 抓取逻辑
├── templates\
│   └── index.html          # 前端页面
├── cache\
│   └── activities.json     # 自动生成的缓存（首次访问后）
├── start.bat               # 一键启动脚本（下方有内容）
└── DEPLOY.md               # 本文件
```

## 一、依赖安装

```powershell
pip install scrapling flask waitress
```

> 不需要 `scrapling[fetchers]`，因为这个项目用了 `Selector` + 自带的 `urllib`，不需要浏览器和 curl_cffi。如果之前已经装过 fetchers 版本也没关系。

## 二、本地测试

```powershell
cd D:\errew
python -m waitress --host=0.0.0.0 --port=80 app:app
```

浏览器打开 `http://localhost`，看到活动卡片即成功。

## 三、修改管理员密钥

打开 `app.py`，找到这一行改掉：

```python
ADMIN_TOKEN = "change-me-please"
```

手动触发刷新的方法（不依赖定时）：

```powershell
Invoke-WebRequest -Method POST -Uri 'http://your-domain/api/refresh' -Headers @{'X-Token'='你设置的密钥'}
```

## 四、开放端口（公网访问）

如果服务器有公网 IP：

1. **打开 Windows 防火墙**
   ```powershell
   New-NetFirewallRule -DisplayName "QQ-Speed-Web" -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow
   ```

2. **云服务器还要在云控制台放行 80 端口**（阿里云/腾讯云的"安全组"）

3. **域名解析**：把域名 A 记录指向服务器公网 IP

## 五、开机自启（用 NSSM）

NSSM 把 Python 程序包装成 Windows 服务，开机自动启动 + 崩溃自动重启。

1. 下载 NSSM：<https://nssm.cc/download> → 解压拿到 `nssm.exe`
2. 以**管理员身份**打开 PowerShell：

```powershell
# 假设 nssm.exe 放在 D:\errew\
cd D:\errew

.\nssm.exe install QQSpeedWeb
```

弹出图形界面，填：
- **Path**: `python.exe` 完整路径（用 `(Get-Command python).Source` 查）
- **Startup directory**: `D:\errew`
- **Arguments**: `-m waitress --host=0.0.0.0 --port=80 app:app`

切到 **I/O** 标签，可以指定日志输出文件，比如：
- Output: `D:\errew\logs\stdout.log`
- Error:  `D:\errew\logs\stderr.log`

点 **Install service**，然后：

```powershell
Start-Service QQSpeedWeb           # 启动
Get-Service QQSpeedWeb             # 查看状态
Stop-Service QQSpeedWeb            # 停止
.\nssm.exe remove QQSpeedWeb       # 卸载
```

## 六、一键启动脚本（不用服务也行）

`start.bat`：

```bat
@echo off
cd /d D:\errew
python -m waitress --host=0.0.0.0 --port=80 app:app
pause
```

双击就能启动，但关闭窗口服务会停。生产环境推荐用 NSSM。

## 七、HTTPS（可选）

最简单方案：套一层 IIS 反向代理或 Caddy。

**Caddy 方案**（最省事，自动申请 Let's Encrypt 证书）：

1. 下载 Caddy：<https://caddyserver.com/download>
2. 同目录建 `Caddyfile`：

```
your-domain.com {
    reverse_proxy 127.0.0.1:5000
}
```

3. 启动：`caddy run`
4. 把 app.py 端口改回 5000（不再直接占 80）

## 八、常见问题

**Q: 启动后访问不到？**
- 检查防火墙：`Get-NetFirewallRule -DisplayName "QQ-Speed-Web"`
- 看端口监听：`Get-NetTCPConnection -LocalPort 80`
- 云服务器看安全组放行

**Q: 活动数据没刷新？**
- 看日志，默认 30 分钟刷一次
- 手动触发：访问 `/api/refresh?token=你的密钥`（POST 方法）
- 修改间隔：编辑 `app.py` 里 `REFRESH_INTERVAL_SEC`

**Q: 抓取失败？**
- 服务器能不能访问 `https://speed.qq.com/main.shtml`
- 看 stderr 日志找具体错误

**Q: 想看新闻和赛事，不只是活动卡片？**
- 数据接口 `/api/activities` 已经返回了 `news_list` 和 `match_list`
- 前端 `templates/index.html` 里只渲染了 `activity_cards`，可自行加 tab 切换显示

## 九、监控（可选）

健康检查接口：`GET /healthz` 返回 `{"ok": true, "time": "..."}`

可以接入 UptimeRobot / Uptime Kuma 之类的监控。

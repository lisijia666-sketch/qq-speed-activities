# QQ飞车活动中心 - IIS 部署手册（给 AI 执行）

## 任务目标
在 Windows Server 上部署 Flask 应用，用 IIS 作为前端（处理 80/443、域名、日志），反向代理到本机 Waitress（监听 127.0.0.1:5000）。Waitress 由 NSSM 包装成 Windows 服务实现开机自启 + 崩溃自动重启。

## 总体架构

```
浏览器 → IIS (80/443) → 反向代理 → Waitress (127.0.0.1:5000) → Flask 应用
                                                                ↓
                                                         后台线程每30分钟
                                                         抓取 speed.qq.com
                                                                ↓
                                                       D:\webapp\qq_speed\
                                                       cache\activities.json
```

## 给你（执行 AI）的关键信息

- **应用源码**：用户已将 `qq_speed_all.zip` 上传到服务器。解压后包含本手册（你正在读）、`app.py`、`qq_speed_scraper.py`、`templates/index.html`、`start.bat`、`DEPLOY.md`
- **目标部署目录**：`D:\webapp\qq_speed`（如不存在请创建）
- **应用监听端口**：5000（内部，仅 127.0.0.1）
- **对外端口**：80（HTTP），可选 443（HTTPS）
- **依赖**：Python 3.10+、`scrapling`、`flask`、`waitress`
- **第三方工具**：NSSM（包装服务）
- **IIS 必装模块**：URL Rewrite、Application Request Routing (ARR)

执行前用以下命令确认 Python 已安装：
```powershell
python --version
(Get-Command python).Source
```
如果未安装，先到 <https://www.python.org/downloads/windows/> 装 Python 3.11+，安装时勾选 **Add Python to PATH**。

---

## 步骤 1：放置应用文件

```powershell
# 创建目录
New-Item -ItemType Directory -Path D:\webapp\qq_speed -Force

# 假设 zip 在 D:\qq_speed_all.zip，按用户实际位置调整
Expand-Archive -Path D:\qq_speed_all.zip -DestinationPath D:\webapp\qq_speed -Force

# 验证结构
Get-ChildItem D:\webapp\qq_speed -Recurse | Select-Object FullName
```

**期望看到**：
```
D:\webapp\qq_speed\app.py
D:\webapp\qq_speed\qq_speed_scraper.py
D:\webapp\qq_speed\start.bat
D:\webapp\qq_speed\templates\index.html
```

---

## 步骤 2：安装 Python 依赖

```powershell
cd D:\webapp\qq_speed
pip install scrapling flask waitress

# 验证
python -c "import flask, waitress, scrapling; print('OK')"
```

**期望输出**：`OK`

---

## 步骤 3：修改管理员密钥（必做，安全）

`app.py` 里有一行：
```python
ADMIN_TOKEN = "change-me-please"
```

用 PowerShell 改成随机串：

```powershell
$token = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 32 | ForEach-Object { [char]$_ })
(Get-Content D:\webapp\qq_speed\app.py) -replace 'ADMIN_TOKEN = "change-me-please"', "ADMIN_TOKEN = `"$token`"" | Set-Content D:\webapp\qq_speed\app.py
Write-Host "新 token: $token"
Write-Host "请告知用户保存此 token（用于手动触发 /api/refresh 接口）"
```

---

## 步骤 4：本地启动测试（确认应用能跑）

```powershell
cd D:\webapp\qq_speed
Start-Process powershell -ArgumentList "-NoExit","-Command","python -m waitress --host=127.0.0.1 --port=5000 app:app"

# 等 5 秒后验证
Start-Sleep -Seconds 5
$h = Invoke-WebRequest -Uri 'http://127.0.0.1:5000/healthz' -UseBasicParsing
Write-Host "/healthz status: $($h.StatusCode), body: $($h.Content)"

$api = Invoke-WebRequest -Uri 'http://127.0.0.1:5000/api/activities' -UseBasicParsing -TimeoutSec 30
$json = $api.Content | ConvertFrom-Json
Write-Host "活动卡片数: $($json.activity_cards.Count)"
```

**期望**：healthz 返回 200，活动卡片数 > 0。

测试成功后，关闭那个 PowerShell 窗口（停掉测试进程）。

---

## 步骤 5：安装 NSSM 并注册为 Windows 服务

```powershell
# 下载 NSSM
$nssmZip = "$env:TEMP\nssm.zip"
Invoke-WebRequest -Uri 'https://nssm.cc/release/nssm-2.24.zip' -OutFile $nssmZip
Expand-Archive -Path $nssmZip -DestinationPath "$env:TEMP\nssm" -Force
$nssmExe = Get-ChildItem "$env:TEMP\nssm" -Recurse -Filter 'nssm.exe' | Where-Object { $_.FullName -like '*win64*' } | Select-Object -First 1
Copy-Item $nssmExe.FullName -Destination 'D:\webapp\qq_speed\nssm.exe'

# 拿 Python 路径
$pythonPath = (Get-Command python).Source
Write-Host "Python 路径: $pythonPath"

# 创建日志目录
New-Item -ItemType Directory -Path 'D:\webapp\qq_speed\logs' -Force | Out-Null

# 注册服务
& 'D:\webapp\qq_speed\nssm.exe' install QQSpeedWeb $pythonPath '-m' 'waitress' '--host=127.0.0.1' '--port=5000' 'app:app'
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb AppDirectory 'D:\webapp\qq_speed'
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb AppStdout 'D:\webapp\qq_speed\logs\stdout.log'
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb AppStderr 'D:\webapp\qq_speed\logs\stderr.log'
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb AppRotateFiles 1
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb AppRotateBytes 10485760
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb Start SERVICE_AUTO_START
& 'D:\webapp\qq_speed\nssm.exe' set QQSpeedWeb Description 'QQ飞车活动中心 Flask 应用，监听 127.0.0.1:5000'

# 启动
Start-Service QQSpeedWeb
Start-Sleep -Seconds 5

# 验证
Get-Service QQSpeedWeb
(Invoke-WebRequest -Uri 'http://127.0.0.1:5000/healthz' -UseBasicParsing).Content
```

**期望**：
- Service Status 是 `Running`
- healthz 返回 `{"ok":true,"time":"..."}`

**如果失败**：查看 `D:\webapp\qq_speed\logs\stderr.log` 找原因。

---

## 步骤 6：安装 IIS 及必要模块

### 6.1 启用 IIS 角色

```powershell
# Windows Server
Install-WindowsFeature -Name Web-Server, Web-WebServer, Web-Common-Http, Web-Default-Doc, Web-Http-Errors, Web-Static-Content, Web-Http-Logging, Web-Mgmt-Console, Web-ASP-Net45 -IncludeManagementTools

# Windows 10/11 桌面版改用这个（如果是桌面系统而非 Server）：
# Enable-WindowsOptionalFeature -Online -FeatureName IIS-WebServerRole, IIS-WebServer, IIS-CommonHttpFeatures, IIS-StaticContent, IIS-DefaultDocument, IIS-HttpErrors, IIS-ManagementConsole -All
```

### 6.2 安装 URL Rewrite 和 ARR

通过 Web Platform Installer 或直接下载安装包：

```powershell
# 下载 URL Rewrite 2.1
$urlrewrite = "$env:TEMP\rewrite_amd64_en-US.msi"
Invoke-WebRequest -Uri 'https://download.microsoft.com/download/1/2/8/128E2E22-C1B9-44A4-BE2A-5859ED1D4592/rewrite_amd64_en-US.msi' -OutFile $urlrewrite
Start-Process msiexec.exe -ArgumentList "/i `"$urlrewrite`" /qn" -Wait

# 下载 ARR 3.0
$arr = "$env:TEMP\requestRouter_amd64.msi"
Invoke-WebRequest -Uri 'https://download.microsoft.com/download/E/9/8/E9849D6A-020E-47E4-9FD0-A023E99B54EB/requestRouter_amd64.msi' -OutFile $arr
Start-Process msiexec.exe -ArgumentList "/i `"$arr`" /qn" -Wait

# 重启 IIS
iisreset
```

### 6.3 启用 ARR 的代理功能（关键，默认是关的）

```powershell
Import-Module WebAdministration
# 启用 proxy
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'enabled' -Value 'True'
# 关闭 reverseRewriteHostInResponseHeaders 避免重写 location
Set-WebConfigurationProperty -PSPath 'MACHINE/WEBROOT/APPHOST' -Filter 'system.webServer/proxy' -Name 'reverseRewriteHostInResponseHeaders' -Value 'False'
```

---

## 步骤 7：创建 IIS 站点

### 7.1 新建一个空目录作为站点根（IIS 需要一个物理路径，但实际内容由反代提供）

```powershell
New-Item -ItemType Directory -Path 'C:\inetpub\qq_speed_site' -Force
```

### 7.2 创建站点 + 应用池

```powershell
Import-Module WebAdministration

# 删掉默认站点（可选，如果 80 端口被默认站点占用就要删）
if (Get-Website -Name 'Default Web Site' -ErrorAction SilentlyContinue) {
    Stop-Website -Name 'Default Web Site'
    Remove-Website -Name 'Default Web Site'
}

# 应用池
if (-not (Get-IISAppPool -Name 'QQSpeedPool' -ErrorAction SilentlyContinue)) {
    New-WebAppPool -Name 'QQSpeedPool'
    Set-ItemProperty 'IIS:\AppPools\QQSpeedPool' -Name managedRuntimeVersion -Value ''  # 不需要 .NET
}

# 站点
New-Website -Name 'QQSpeedWeb' -PhysicalPath 'C:\inetpub\qq_speed_site' -ApplicationPool 'QQSpeedPool' -Port 80 -Force
```

### 7.3 写 web.config 配置反向代理

```powershell
$webConfig = @'
<?xml version="1.0" encoding="UTF-8"?>
<configuration>
  <system.webServer>
    <rewrite>
      <rules>
        <rule name="ReverseProxyToWaitress" stopProcessing="true">
          <match url="(.*)" />
          <action type="Rewrite" url="http://127.0.0.1:5000/{R:1}" />
          <serverVariables>
            <set name="HTTP_X_FORWARDED_HOST" value="{HTTP_HOST}" />
            <set name="HTTP_X_FORWARDED_PROTO" value="{CACHE_URL:0:5}" />
          </serverVariables>
        </rule>
      </rules>
    </rewrite>
    <httpErrors errorMode="Detailed" />
    <httpProtocol>
      <customHeaders>
        <remove name="X-Powered-By" />
      </customHeaders>
    </httpProtocol>
  </system.webServer>
</configuration>
'@
Set-Content -Path 'C:\inetpub\qq_speed_site\web.config' -Value $webConfig -Encoding UTF8
```

> 注意：URL Rewrite 写入 serverVariables 前需要把这俩加入 allowedServerVariables，下面一步处理。

### 7.4 允许 serverVariables（关键，否则 web.config 启动报 500.50）

```powershell
Add-WebConfiguration -Filter "system.webServer/rewrite/allowedServerVariables" -Value @{name='HTTP_X_FORWARDED_HOST'} -PSPath 'MACHINE/WEBROOT/APPHOST'
Add-WebConfiguration -Filter "system.webServer/rewrite/allowedServerVariables" -Value @{name='HTTP_X_FORWARDED_PROTO'} -PSPath 'MACHINE/WEBROOT/APPHOST'
```

### 7.5 重启 IIS 让配置生效

```powershell
iisreset
```

---

## 步骤 8：防火墙放行 80（和 443，如要 HTTPS）

```powershell
New-NetFirewallRule -DisplayName 'IIS-HTTP-80' -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName 'IIS-HTTPS-443' -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow -ErrorAction SilentlyContinue
```

> **云服务器还需到云控制台「安全组」放行 80/443 端口**，这个 AI 在服务器内做不了，请告知用户去云控制台操作。

---

## 步骤 9：验证整链路

```powershell
# 本地直连 Waitress（应该 200）
Write-Host "=== 测试 1: 直连 Waitress ==="
(Invoke-WebRequest -Uri 'http://127.0.0.1:5000/healthz' -UseBasicParsing).StatusCode

# 通过 IIS 反代（应该 200）
Write-Host "=== 测试 2: 通过 IIS ==="
(Invoke-WebRequest -Uri 'http://127.0.0.1/healthz' -UseBasicParsing).StatusCode

# 首页
Write-Host "=== 测试 3: 首页 HTML ==="
$page = Invoke-WebRequest -Uri 'http://127.0.0.1/' -UseBasicParsing
if ($page.Content -match 'QQ飞车 · 活动中心') { Write-Host "首页 OK" } else { Write-Host "首页异常" }

# 活动 API
Write-Host "=== 测试 4: 活动数据 ==="
$api = Invoke-WebRequest -Uri 'http://127.0.0.1/api/activities' -UseBasicParsing
$json = $api.Content | ConvertFrom-Json
Write-Host "活动卡片: $($json.activity_cards.Count)"
```

**期望**：全部 200，活动卡片数 > 0。

如果失败，按"故障排查"逐项检查。

---

## 步骤 10：可选 - 配置 HTTPS

需要先有域名 + SSL 证书：

1. 在 IIS 管理器中绑定证书：
```powershell
# 假设证书已导入到 LocalMachine\My，thumbprint 已知
$thumbprint = '你的证书指纹'
New-WebBinding -Name 'QQSpeedWeb' -Protocol 'https' -Port 443 -HostHeader 'your-domain.com'
$binding = Get-WebBinding -Name 'QQSpeedWeb' -Protocol 'https'
$binding.AddSslCertificate($thumbprint, 'My')
```

2. 想强制 HTTP → HTTPS，在 web.config 的 `<rules>` 最前面加一条规则（让用户提供域名后再操作）。

---

## 故障排查

| 现象 | 排查 |
|---|---|
| `Get-Service QQSpeedWeb` 显示 Stopped | 看 `D:\webapp\qq_speed\logs\stderr.log` |
| `http://127.0.0.1:5000` 不通 | 服务没起来，重启 `Restart-Service QQSpeedWeb` |
| `http://127.0.0.1` 返回 502/504 | ARR 没启用代理（回到 6.3），或后端没起来 |
| 返回 500.50 含 "server variables" | 没执行 7.4 的 Add-WebConfiguration |
| 返回 404 但路径正确 | web.config 的 rewrite 规则没生效，看 IIS 模块是否安装了 URL Rewrite |
| 外网访问不到 | 防火墙（步骤 8）或云控制台安全组没放行 |
| Python `ModuleNotFoundError` | 服务运行账户和你测试用账户的 Python 环境不同，确认 `(Get-Command python).Source` 指向同一个 |

查看 IIS 详细错误（开发期临时打开，部署稳定后关掉）：
```powershell
Set-WebConfigurationProperty -PSPath "IIS:\Sites\QQSpeedWeb" -Filter "system.webServer/httpErrors" -Name "errorMode" -Value "Detailed"
```

查看 Waitress 日志：
```powershell
Get-Content D:\webapp\qq_speed\logs\stdout.log -Tail 50
Get-Content D:\webapp\qq_speed\logs\stderr.log -Tail 50
```

---

## 部署完成检查清单

- [ ] `Get-Service QQSpeedWeb` 显示 Running 且 StartType = Automatic
- [ ] `http://127.0.0.1:5000/healthz` 返回 200
- [ ] `http://127.0.0.1/healthz` 返回 200（IIS 反代生效）
- [ ] 浏览器访问 `http://服务器公网IP/` 能看到活动卡片
- [ ] 重启服务器后服务自动恢复（可选验证）

完成后请向用户报告：
1. 服务器公网 IP / 访问 URL
2. ADMIN_TOKEN 值（用于手动调 `/api/refresh`）
3. 日志位置：`D:\webapp\qq_speed\logs\`
4. 服务管理命令（启动/停止/重启）

---

## 后期日常运维

```powershell
# 启停
Start-Service QQSpeedWeb
Stop-Service QQSpeedWeb
Restart-Service QQSpeedWeb

# 看日志
Get-Content D:\webapp\qq_speed\logs\stdout.log -Tail 100 -Wait

# 更新代码（覆盖后重启服务）
# 1. 把新文件解压覆盖到 D:\webapp\qq_speed\
# 2. Restart-Service QQSpeedWeb

# 手动触发抓取
Invoke-WebRequest -Method POST -Uri 'http://127.0.0.1/api/refresh' -Headers @{'X-Token'='你的token'}
```

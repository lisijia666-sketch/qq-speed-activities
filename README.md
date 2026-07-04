# QQ飞车活动中心

一个自动抓取 QQ飞车官方活动信息的爬虫和 Web 展示应用。

## 功能特性

- 🎮 自动抓取 QQ飞车官方活动中心的活动信息
- 🔄 每 30 分钟自动刷新缓存
- ⚡ 用户访问时直接读取缓存，响应极快
- 🌐 Flask Web 应用，支持手动刷新接口
- 📱 响应式前端页面设计

## 项目结构

```
├── app.py                 # Flask Web 应用主程序
├── qq_speed_scraper.py    # QQ飞车活动爬虫模块
├── templates/
│   └── index.html         # 前端页面模板
├── cache/
│   └── activities.json    # 活动数据缓存（运行时生成）
├── start.bat              # Windows 启动脚本
├── DEPLOY.md              # 部署说明
└── IIS_DEPLOY_FOR_AI.md   # IIS 部署详细指南
```

## 快速开始

### 环境要求

- Python 3.8+
- Flask

### 安装依赖

```bash
pip install flask requests
```

### 启动应用

**方式一：直接运行**
```bash
python app.py
```

**方式二：使用启动脚本**
```bash
start.bat
```

启动后访问 http://localhost:5000 即可查看活动信息。

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/` | GET | 主页面，展示活动列表 |
| `/api/activities` | GET | 获取活动数据 JSON |
| `/api/refresh` | POST | 手动触发刷新（需要 token） |

### 手动刷新

```bash
curl -X POST http://localhost:5000/api/refresh \
  -H "Authorization: Bearer change-me-please"
```

## 配置说明

在 `app.py` 中可以修改以下配置：

```python
REFRESH_INTERVAL_SEC = 30 * 60  # 自动刷新间隔（秒）
ADMIN_TOKEN = "change-me-please"  # 手动刷新接口的密钥
```

## 部署指南

### Windows IIS 部署

详见 [IIS_DEPLOY_FOR_AI.md](IIS_DEPLOY_FOR_AI.md)

### 通用部署

详见 [DEPLOY.md](DEPLOY.md)

## 技术栈

- **后端**: Python + Flask
- **爬虫**: Requests
- **前端**: HTML + CSS + JavaScript
- **缓存**: JSON 文件缓存

## 许可证

MIT License

## 作者

lisijia666-sketch

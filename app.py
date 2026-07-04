"""
QQ飞车活动中心 Web 应用
- 启动时立即抓取一次
- 之后每 30 分钟后台自动刷新
- 用户访问读缓存，响应极快
"""
import json
import logging
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from qq_speed_scraper import fetch_all

ROOT       = Path(__file__).parent
CACHE_FILE = ROOT / "cache" / "activities.json"
REFRESH_INTERVAL_SEC = 30 * 60          # 30 分钟
ADMIN_TOKEN = "change-me-please"        # 手动刷新接口的密钥，部署前改

CACHE_FILE.parent.mkdir(exist_ok=True)

app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("app")

_data_lock = threading.Lock()


def _save(data: dict) -> None:
    tmp = CACHE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CACHE_FILE)


def _load() -> dict | None:
    if not CACHE_FILE.exists():
        return None
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception as e:
        log.warning("缓存读取失败：%s", e)
        return None


def refresh_cache() -> dict:
    """抓一次写入缓存，加锁防并发抓取"""
    with _data_lock:
        log.info("开始抓取...")
        try:
            data = fetch_all()
            _save(data)
            log.info(
                "抓取完成：活动卡片 %d，新闻 %d，赛事 %d",
                len(data["activity_cards"]),
                len(data["news_list"]),
                len(data["match_list"]),
            )
            return data
        except Exception as e:
            log.exception("抓取失败：%s", e)
            raise


def _bg_loop():
    """后台守护线程：定期刷新"""
    # 启动后稍等一下，让 web 服务先起来
    time.sleep(2)
    while True:
        try:
            refresh_cache()
        except Exception:
            pass
        time.sleep(REFRESH_INTERVAL_SEC)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/activities")
def api_activities():
    """返回缓存数据；如缓存不存在则同步抓一次"""
    data = _load()
    if data is None:
        data = refresh_cache()
    return jsonify(data)


@app.route("/api/expiring")
def api_expiring():
    """返回 N 小时内即将结束的活动（不含已结束的）。
    使用：GET /api/expiring?hours=24
    """
    try:
        hours = int(request.args.get("hours", 24))
    except ValueError:
        return jsonify({"error": "hours must be int"}), 400

    data = _load() or refresh_cache()
    now = datetime.now()
    expiring = []
    for act in data.get("activity_cards", []):
        end_str = act.get("end_time")
        if not end_str:
            continue
        try:
            end = datetime.strptime(end_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        delta_sec = (end - now).total_seconds()
        if 0 < delta_sec <= hours * 3600:
            expiring.append({
                **act,
                "hours_left": round(delta_sec / 3600, 1),
            })

    expiring.sort(key=lambda a: a["hours_left"])
    return jsonify({
        "now":        now.strftime("%Y-%m-%d %H:%M:%S"),
        "within_hrs": hours,
        "count":      len(expiring),
        "items":      expiring,
    })


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    """管理员手动刷新"""
    token = request.headers.get("X-Token") or request.args.get("token")
    if token != ADMIN_TOKEN:
        return jsonify({"error": "unauthorized"}), 401
    data = refresh_cache()
    return jsonify({"ok": True, "updated_at": data["updated_at"]})


@app.route("/healthz")
def healthz():
    return {"ok": True, "time": datetime.now().isoformat()}


def start_background_refresher():
    t = threading.Thread(target=_bg_loop, name="refresher", daemon=True)
    t.start()


# 不管开发模式 (flask run) 还是 waitress 启动，都启用后台刷新
start_background_refresher()


if __name__ == "__main__":
    # 仅本地开发用
    app.run(host="0.0.0.0", port=5000, debug=False)

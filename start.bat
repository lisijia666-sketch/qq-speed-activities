@echo off
chcp 65001 >nul
cd /d %~dp0
echo ========================================
echo   QQ飞车活动中心 - 启动中...
echo   访问地址: http://localhost
echo   停止服务: 关闭本窗口或按 Ctrl+C
echo ========================================
python -m waitress --host=0.0.0.0 --port=80 app:app
pause

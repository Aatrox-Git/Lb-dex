@echo off
cd /d "%~dp0"
start "" "http://127.0.0.1:8000/"
python serve_dex.py 8000
if errorlevel 1 (
    wsl -d Ubuntu-26.04 -- python3 /mnt/e/nulldex-main/hackdex/serve_dex.py 8000
)
pause

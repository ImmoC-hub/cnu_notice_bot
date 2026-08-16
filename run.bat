@echo off
cd /d "%~dp0"
call .venv\Scripts\activate
python notice_bot\main.py
pause

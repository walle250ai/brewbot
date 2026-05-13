@echo off
cd /d D:\ROBO\brewbot
.venv\Scripts\python.exe -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload

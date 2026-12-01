@echo off
title ExamNexus AI
cd /d "%~dp0"
start "ExamNexus Backend" cmd /k "cd /d %~dp0backend && call .venv\Scripts\activate && uvicorn app.main:app --reload --port 8000"
start "ExamNexus Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"
timeout /t 6 >nul
start http://localhost:5173

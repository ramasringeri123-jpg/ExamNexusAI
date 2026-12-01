@echo off
title ExamNexus AI - Setup
echo ===== ExamNexus AI setup =====
cd /d "%~dp0backend"
if not exist .venv (
  echo Creating Python virtual environment...
  python -m venv .venv || (echo Python not found. Install Python 3.10-3.12 and tick "Add to PATH". & pause & exit /b 1)
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
cd /d "%~dp0frontend"
echo Installing frontend packages...
call npm install || (echo Node.js not found. Install Node 18+ from nodejs.org & pause & exit /b 1)
echo.
echo Setup complete. Edit backend\.env to add your LLM API key, then run start.bat
pause

@echo off
rem Käynnistää demon paikallisesti: http://127.0.0.1:5000
cd /d "%~dp0"
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\pip install -r requirements.txt
)
if "%1"=="testidata" .venv\Scripts\python testidata.py --historia
start "" http://127.0.0.1:5000
.venv\Scripts\python app.py

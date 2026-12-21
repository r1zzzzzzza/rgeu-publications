@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
.venv\Scripts\python.exe manage.py migrate
if errorlevel 1 goto failed
.venv\Scripts\python.exe manage.py seed_demo
if errorlevel 1 goto failed
.venv\Scripts\python.exe manage.py import_articles
if errorlevel 1 goto failed
.venv\Scripts\python.exe manage.py import_elibrary
if errorlevel 1 goto failed
.venv\Scripts\python.exe manage.py runserver
exit /b
:failed
echo Setup failed. See README.md and the error above.
pause

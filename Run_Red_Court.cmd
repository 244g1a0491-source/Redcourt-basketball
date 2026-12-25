@echo off
setlocal
cd /d "%~dp0"
echo Red Court 6.0 - Local preview
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Open http://127.0.0.1:8000 in your browser.
".venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1
pause
exit /b
:failed
echo Setup failed. Check that Python 3.12 and its launcher are installed.
pause
exit /b 1

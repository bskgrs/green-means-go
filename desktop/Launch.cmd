@echo off
setlocal
set "GMG_PY=%~dp0..\.venv\Scripts\pythonw.exe"
if not exist "%GMG_PY%" (
  echo The project Python environment is missing. See desktop\README.md.
  pause
  exit /b 1
)
start "Green Means Go" "%GMG_PY%" -B "%~dp0app.py"


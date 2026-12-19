@echo off
rem Double-click to open the Arsenal Patch window. Needs Python 3.8+ from python.org.
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 gui.py & exit /b)
where pythonw >nul 2>nul && (start "" pythonw gui.py & exit /b)
where py >nul 2>nul && (py -3 gui.py & exit /b)
python gui.py
if errorlevel 1 (
  echo.
  echo Python was not found or the tool failed. See "Problems and fixes" in README.md.
  pause
)

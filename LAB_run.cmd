@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or newer is required. Install Python from python.org.
  pause
  exit /b 1
)
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
  echo Python 3.10 or newer is required.
  pause
  exit /b 1
)
where gh >nul 2>nul
if errorlevel 1 (
  echo GitHub CLI is required. Install it from cli.github.com.
  pause
  exit /b 1
)
gh auth status >nul 2>nul
if errorlevel 1 (
  echo Sign in using gh auth login, then restart this launcher.
  pause
  exit /b 1
)
echo Open http://127.0.0.1:8765/ in your browser after server starts.
py -3 -m runner.local_ci --enable-dispatch
if errorlevel 1 pause

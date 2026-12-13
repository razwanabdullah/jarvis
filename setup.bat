@echo off
cd /d "%~dp0"
echo.
echo  J.A.R.V.I.S. setup
echo  ------------------
where python >nul 2>nul || (echo Python was not found. Install Python 3.11+ from python.org and tick "Add python.exe to PATH". & pause & exit /b 1)
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt || (echo. & echo Some packages failed to install. Scroll up to see which. & pause & exit /b 1)
echo.
echo Installing the "Hey Jarvis" wake word (optional)...
pip install -r requirements-wake.txt || echo Wake word could not be installed. Jarvis still works with the mic button.
if not exist .env copy .env.example .env >nul
echo.
echo Setup complete. Open the .env file, paste your Anthropic API key after ANTHROPIC_API_KEY=, then double-click run.bat
pause

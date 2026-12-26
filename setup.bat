@echo off
cd /d "%~dp0"
python --version || (echo Install Python from python.org first & pause & exit /b)
python src\setup.py
pause

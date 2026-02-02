@echo off
title SAIR Smart System Launcher
echo ==========================================
echo     🚀 Starting SAIR Smart System
echo ==========================================

:: Move to the directory where this script is located
cd /d %~dp0

:: Check if Python is installed
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python is not installed. Please install it first.
    pause
    exit /b
)

:: Run the launcher
python launcher.py
pause

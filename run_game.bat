@echo off
setlocal
title BORDER LINES
cd /d "%~dp0"

rem 1. Use a Python that already has pygame
set "PY="
python -c "import pygame" >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY goto run
py -3 -c "import pygame" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if defined PY goto run

rem 2. No pygame yet: find any Python 3 and install it
python -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY goto install
py -3 -c "import sys; sys.exit(sys.version_info < (3, 8))" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
if defined PY goto install

echo Python 3.8 or newer was not found.
echo Install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" in the installer.
echo Then start this file again.
pause
exit /b 1

:install
echo First start: installing pygame, please wait...
%PY% -m pip install -r requirements.txt
if not errorlevel 1 goto run
echo Trying pygame-ce instead...
%PY% -m pip install pygame-ce
if not errorlevel 1 goto run
echo.
echo [ERROR] Could not install pygame. Check your internet connection.
pause
exit /b 1

:run
echo Starting BORDER LINES...
%PY% main.py %*
if "%errorlevel%"=="0" exit /b 0
echo.
echo [ERROR] The game stopped with an error. The text above says why.
pause
exit /b 1

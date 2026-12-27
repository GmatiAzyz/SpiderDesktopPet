@echo off
setlocal
set "QTWEBENGINE_CHROMIUM_FLAGS=--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --enable-webgl --enable-logging=stderr --log-level=1"
python -u "%~dp0main.py" %*
if errorlevel 1 pause

@echo off
title Wardrobe Studio: Install
if not exist "%~dp0setup\python\python.exe" goto notextracted
"%~dp0setup\python\python.exe" -I -B "%~dp0setup\easy.py" install
echo.
pause
exit /b
:notextracted
echo Extract the whole zip first: right-click it and choose Extract All.
echo Then run Install.bat from the extracted folder.
echo.
pause

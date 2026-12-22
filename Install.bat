@echo off
title Leonida Outfitters: Install
if not exist "%~dp0setup\python\python.exe" goto notextracted
"%~dp0setup\python\python.exe" -I -B "%~dp0setup\easy.py" install %1
if %errorlevel% lss 0 echo The installer crashed. Extract the zip again into a new folder, restart the PC and run Install.bat there.
echo.
pause
exit /b
:notextracted
echo Extract the whole zip first: right-click it and choose Extract All.
echo Then run Install.bat from the extracted folder.
echo.
pause

@echo off
title Leonida Outfitters: Uninstall
if not exist "%~dp0setup\python\python.exe" goto notextracted
"%~dp0setup\python\python.exe" -I -B "%~dp0setup\easy.py" uninstall %1
if %errorlevel% lss 0 echo The uninstaller crashed. Restart the PC and run Uninstall.bat again.
echo.
pause
exit /b
:notextracted
echo Extract the whole zip first: right-click it and choose Extract All.
echo Then run Uninstall.bat from the extracted folder.
echo.
pause

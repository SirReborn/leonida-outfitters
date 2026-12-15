@echo off
rem Builds the two import libraries plugins link from the .def files beside this file:
rem   ViceHook.lib  from ViceHook-common.def (only what every ViceHook.dll exports)
rem   UiKit.lib     from UiKit.def (UiKit.dll, linked delay-loaded by the plugins)
rem Run after changing either .def (VS 2022 Build Tools). The plugins' CMakeLists link these two files.
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
cd /d "%~dp0" || exit /b 1
lib /nologo /def:ViceHook-common.def /machine:x64 /out:ViceHook.lib || exit /b 1
lib /nologo /def:UiKit.def /machine:x64 /out:UiKit.lib || exit /b 1
del /q ViceHook.exp UiKit.exp 2>nul
echo libs OK

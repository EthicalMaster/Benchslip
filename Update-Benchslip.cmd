@echo off
pushd "%~dp0"
py -3 -I update_benchslip.py %*
if errorlevel 1 pause
popd

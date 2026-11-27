@echo off
py -3 -I "%~dp0Benchslip.pyz" dashboard
if errorlevel 1 pause

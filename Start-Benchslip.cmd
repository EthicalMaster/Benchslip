@echo off
py -3 -I "%~dp0Benchslip.pyz" gui
if errorlevel 1 pause

@echo off
rem Double-click: play stage 2 of the original in BizHawk; close BizHawk and an MP4 of it is made (tools\tmnt3-nes\record.py).
python "%~dp0..\..\..\tools\tmnt3-nes\record.py" original %*
if errorlevel 1 pause

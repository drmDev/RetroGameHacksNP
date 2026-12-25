@echo off
rem Double-click: play stage 2 in BizHawk; close BizHawk and an MP4 of it is made (tools\ssw\video\record.py).
python "%~dp0..\..\..\tools\ssw\video\record.py" original
if errorlevel 1 pause

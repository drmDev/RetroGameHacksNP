@echo off
rem Double-click: play stage 1 in BizHawk (keyboard M at the boss = a clip from there); close BizHawk and the MP4s are made.
python "%~dp0..\..\..\tools\ssw\video\record.py" original --stage 1
if errorlevel 1 pause

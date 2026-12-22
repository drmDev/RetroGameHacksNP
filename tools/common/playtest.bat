@echo off
rem Start a recorded play test: playtest.bat <game folder> (or double-click <game>\playtest.bat).
rem Opens BizHawk on the newest build of the hack; keyboard M marks a moment for Claude.
python "%~dp0playtest.py" start %*
if errorlevel 1 pause

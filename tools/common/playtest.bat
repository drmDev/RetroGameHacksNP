@echo off
rem Start a recorded play test: playtest.bat <game> (or double-click playtest.bat in the game's folder).
rem Opens BizHawk on the newest build of the hack; keyboard M marks a moment for Claude.
python "%~dp0playtest.py" start %*
if errorlevel 1 pause

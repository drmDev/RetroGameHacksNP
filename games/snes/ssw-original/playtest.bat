@echo off
rem Double-click: play the SA-1 build in BizHawk, recorded for Claude (keyboard M marks a moment).
rem See tools\common\playtest.py. Savestates are fine; avoid Reboot/Power.
call "%~dp0..\..\..\tools\common\playtest.bat" ssw-original --rom "%~dp0Super Star Wars (SA-1).sfc"

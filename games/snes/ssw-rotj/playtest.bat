@echo off
rem Double-click: play the SA-1 build of Return of the Jedi (title stage select) in BizHawk, recorded for Claude
rem (keyboard M marks a moment). Left/Right on the title pick the stage.
rem The recording also feeds the code map: trace.lua REPLAY=<session>.
rem See tools\common\playtest.py. Savestates are fine; avoid Reboot/Power.
call "%~dp0..\..\..\tools\common\playtest.bat" ssw-rotj --rom "%~dp0Super Return of the Jedi (SA-1).sfc"

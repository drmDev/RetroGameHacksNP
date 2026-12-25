@echo off
rem Double-click: test co-op alone with one controller; a script plays the other player (tools\tsb\practice.lua).
rem T = switch player, R or Select = same play again, Y = helper off/on, M = mark for Claude. Recorded like playtest.bat.
call "%~dp0..\..\..\tools\common\playtest.bat" tsb --practice

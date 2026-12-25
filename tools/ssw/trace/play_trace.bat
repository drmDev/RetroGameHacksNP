@echo off
rem Play Super Star Wars in BizHawk while record.lua records it (Windows cmd). Full speed: it
rem only saves the pad input of each frame and a savestate per segment; the code map is made
rem later by replaying the recording headless (trace.lua REPLAY=...).
rem usage: play_trace.bat [rom]   (default: the original ROM in ssw-original)
rem Output: games\snes\ssw-original\prof\rec_play_<number>\ (a new folder per session).
rem Savestates are fine (load only ones made with the same ROM); avoid Reboot/Power in BizHawk.
rem Sound is on here: it runs with play_config.ini, the user's BizHawk config.ini with the bsnes
rem core selected and "SoundEnabled": true, remade at every launch.
set REPO=%~dp0..\..\..
set ROM=%~1
if "%ROM%"=="" set ROM=%REPO%\games\snes\ssw-original\Super Star Wars (USA) (Rev 1).sfc
set BH_DIR=%REPO%\games\snes\ssw-original\prof
set TAG=play_%RANDOM%
if not exist "%BH_DIR%" mkdir "%BH_DIR%"
rem play_config.ini: the user's BizHawk config with the bsnes core (WRAM domain) and sound on
powershell -NoProfile -Command "$t = [IO.File]::ReadAllText('C:\Games\_MISC\BizHawk\config.ini') -replace '\"SNES\": \"Snes9x\"', '\"SNES\": \"BSNESv115+\"' -replace '\"SoundEnabled\": false', '\"SoundEnabled\": true'; [IO.File]::WriteAllText($env:BH_DIR + '\play_config.ini', $t)"
cd /d C:\Games\_MISC\BizHawk
EmuHawk.exe --config="%BH_DIR%\play_config.ini" --lua="%REPO%\tools\ssw\trace\record.lua" "%ROM%"

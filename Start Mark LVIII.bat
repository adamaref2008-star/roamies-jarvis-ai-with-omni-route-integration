@echo off
rem Starts Mark LVIII through the launcher: updates, crash recovery, rollback.
cd /d "%~dp0"
where pythonw >nul 2>nul && (start "" pythonw launcher.py) || (python launcher.py)

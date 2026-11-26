@echo off
rem ===================================================================
rem  Demonstração SEM o ESP32: simula a água subindo rápido até o alerta.
rem  O painel mostra "MODO SIMULADO". Rode com o iniciar.bat já aberto.
rem ===================================================================
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" simulator\simulator.py --scenario fast_rise --duration 110 --interval 3 --start-level 1 --trial-prefix "demo "
pause

@echo off
rem ===================================================================
rem  Liga o sistema e abre o painel no navegador:
rem   1) backend (esta janela)  2) ponte USB (outra janela)
rem  A ponte USB le o ESP32 pelo cabo: o painel funciona MESMO SEM Wi-Fi.
rem  Para GRAVAR o ESP32 no VS Code, feche antes a janela "Ponte USB".
rem  Para desligar tudo: feche as duas janelas.
rem ===================================================================
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo [ERRO] Ambiente nao instalado. Rode instalar.bat primeiro.
  pause
  exit /b 1
)
echo.
echo Painel: http://localhost:8000/explicar
echo IP deste computador (BACKEND_HOST do config.h, se usar Wi-Fi):
ipconfig | findstr /i "IPv4"
echo.
start "Ponte USB - feche antes de gravar o ESP32" cmd /k ".venv\Scripts\python.exe backend\serial_bridge.py"
start "" /b cmd /c "timeout /t 4 >nul && start http://localhost:8000/explicar"
".venv\Scripts\python.exe" backend\run.py
pause

@echo off
rem ===================================================================
rem  Instala o ambiente Python do projeto (rodar UMA vez em cada PC).
rem  Precisa do Python 3.12 instalado (python.org, marque "Add to PATH").
rem  Não apaga nada: se a pasta .venv já existir, só atualiza os pacotes.
rem ===================================================================
chcp 65001 >nul
cd /d "%~dp0"

set PY=
py -3.12 --version >nul 2>&1 && set PY=py -3.12
if not defined PY ( py -3 --version >nul 2>&1 && set PY=py -3 )
if not defined PY ( python --version >nul 2>&1 && set PY=python )
if not defined PY (
  echo [ERRO] Python nao encontrado. Instale o Python 3.12 em https://www.python.org/downloads/
  echo        e marque a opcao "Add python.exe to PATH". Depois rode este arquivo de novo.
  pause
  exit /b 1
)
echo Usando: %PY%
%PY% --version

if not exist ".venv\Scripts\python.exe" (
  echo Criando o ambiente .venv ...
  %PY% -m venv .venv || ( echo [ERRO] falha ao criar .venv & pause & exit /b 1 )
)
echo Instalando pacotes (pode levar alguns minutos na primeira vez) ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt || ( echo [ERRO] falha no pip & pause & exit /b 1 )

echo Testando ...
".venv\Scripts\python.exe" -m pytest -q
echo.
echo Pronto. Para abrir o sistema, de dois cliques em iniciar.bat
pause

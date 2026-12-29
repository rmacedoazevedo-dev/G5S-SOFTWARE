@echo off
setlocal
chcp 65001 >nul
title G5S-SOFTWARE — Automacao de Fluxos e SDA Digital

cd /d "%~dp0"

echo ================================================================
echo   G5S-SOFTWARE — Inicializacao Local (Windows)
echo ================================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERRO] Python 3.11+ nao encontrado no PATH.
    echo Instale em https://www.python.org/downloads/ marcando "Add Python to PATH".
    pause
    exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [1/3] Criando ambiente virtual Python em backend\.venv...
    python -m venv backend\.venv
    if errorlevel 1 (
        echo [ERRO] Falha ao criar ambiente virtual Python.
        pause
        exit /b 1
    )
    echo [2/3] Instalando dependencias do backend...
    backend\.venv\Scripts\pip.exe install --upgrade pip
    backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
    if errorlevel 1 (
        echo [ERRO] Falha ao instalar dependencias Python.
        pause
        exit /b 1
    )
)

if not exist "frontend\dist\index.html" (
    where npm >nul 2>nul
    if errorlevel 1 (
        echo [AVISO] frontend\dist nao encontrado e Node.js/npm nao esta instalado.
        echo Instale o Node.js LTS em https://nodejs.org/ ou baixe o G5S-SOFTWARE.exe pronto no GitHub Actions.
        pause
        exit /b 1
    )
    echo [3/3] Gerando interface web (frontend)...
    pushd frontend
    call npm install
    call npm run build
    popd
    if errorlevel 1 (
        echo [ERRO] Falha ao compilar o frontend.
        pause
        exit /b 1
    )
)

echo.
echo Iniciando G5S-SOFTWARE... O navegador abrira automaticamente.
echo.
set PYTHONPATH=%~dp0backend
backend\.venv\Scripts\python.exe backend\g5s_launcher.py

pause

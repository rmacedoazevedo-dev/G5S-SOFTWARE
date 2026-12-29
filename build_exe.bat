@echo off
setlocal
chcp 65001 >nul
title Gerar G5S-SOFTWARE.exe (PyInstaller)

cd /d "%~dp0"

echo ================================================================
echo   Empacotando G5S-SOFTWARE.exe (executavel unico Windows)
echo ================================================================
echo.

echo [1/4] Compilando frontend React...
pushd frontend
call npm install
call npm run build
popd
if errorlevel 1 (
    echo [ERRO] Falha no build do frontend.
    pause
    exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
    echo [2/4] Criando ambiente virtual Python...
    python -m venv backend\.venv
)

echo [3/4] Instalando dependencias + PyInstaller...
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt pyinstaller
if errorlevel 1 (
    echo [ERRO] Falha ao instalar dependencias.
    pause
    exit /b 1
)

echo [4/4] Gerando dist\G5S-SOFTWARE.exe...
backend\.venv\Scripts\pyinstaller.exe ^
  --noconfirm ^
  --clean ^
  --onefile ^
  --name "G5S-SOFTWARE" ^
  --paths "backend" ^
  --add-data "frontend\dist;frontend_dist" ^
  --add-data "backend\app\data;app\data" ^
  --collect-all "docx" ^
  --collect-all "openpyxl" ^
  --hidden-import "uvicorn.logging" ^
  --hidden-import "uvicorn.loops" ^
  --hidden-import "uvicorn.loops.auto" ^
  --hidden-import "uvicorn.protocols" ^
  --hidden-import "uvicorn.protocols.http" ^
  --hidden-import "uvicorn.protocols.http.auto" ^
  --hidden-import "uvicorn.protocols.websockets" ^
  --hidden-import "uvicorn.protocols.websockets.auto" ^
  --hidden-import "uvicorn.lifespan" ^
  --hidden-import "uvicorn.lifespan.on" ^
  backend\g5s_launcher.py

if errorlevel 1 (
    echo [ERRO] Falha no PyInstaller.
    pause
    exit /b 1
)

echo.
echo ================================================================
echo   SUCESSO! Executavel gerado em: dist\G5S-SOFTWARE.exe
echo   Voce pode copiar esse arquivo para qualquer pasta no Windows
echo   e abrir com duplo clique. O banco SQLite sera criado na pasta
echo   "data\g5s_local.db" ao lado do executavel.
echo ================================================================
pause

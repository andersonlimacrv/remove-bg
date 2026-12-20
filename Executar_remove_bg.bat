@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1

if not exist "web\dist\index.html" (
  where npm >nul 2>nul
  if not errorlevel 1 (
    echo Compilando frontend ^(web\dist^)...
    pushd web
    call npm install
    if errorlevel 1 (popd & exit /b 1)
    call npm run build
    if errorlevel 1 (popd & exit /b 1)
    popd
  )
)

where uv >nul 2>nul
if not errorlevel 1 (
  uv run remove-bg serve --open %*
  exit /b %errorlevel%
)

set "PYTHONPATH=%CD%;%PYTHONPATH%"
where py >nul 2>nul
if not errorlevel 1 (
  py -m app.cli serve --open %*
  exit /b %errorlevel%
)
where python >nul 2>nul
if not errorlevel 1 (
  python -m app.cli serve --open %*
  exit /b %errorlevel%
)

echo Nao foi possivel encontrar uv ou python no PATH.
exit /b 1

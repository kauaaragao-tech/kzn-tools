@echo off
chcp 65001 >nul
title KZN Tools
set "K=%LOCALAPPDATA%\KZN Tools"
echo.
echo Instalando o KZN Tools. Leva de 1 a 3 minutos.
echo.
if not exist "%~dp0app\server.py" (
  echo Extraia o zip inteiro antes: botao direito, Extrair tudo.
  pause
  exit /b 1
)
powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -match 'KZN Tools.*(server|boot)\.py' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
if not exist "%K%\bin" mkdir "%K%\bin"
if exist "%K%\app" rmdir /s /q "%K%\app"
xcopy "%~dp0app" "%K%\app\" /e /i /q /y >nul || goto erro
copy /y "%~dp0boot.py" "%K%\boot.py" >nul || goto erro
if exist "%K%\app.anterior" rmdir /s /q "%K%\app.anterior"
if exist "%K%\.versao-com-erro" del /q "%K%\.versao-com-erro"
set "UV_PYTHON_INSTALL_DIR=%K%\python"
set "UV_CACHE_DIR=%K%\cache"
set "UV_UNMANAGED_INSTALL=%K%\bin"
echo 1/3  Baixando o instalador de componentes
if not exist "%K%\bin\uv.exe" powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" >nul 2>&1
if not exist "%K%\bin\uv.exe" goto erro
echo 2/3  Preparando o ambiente
if not exist "%K%\venv\Scripts\python.exe" "%K%\bin\uv.exe" venv -q --managed-python --python 3.12 "%K%\venv" || goto erro
echo 3/3  Baixando os motores de video e imagem
"%K%\bin\uv.exe" pip install -q -U --python "%K%\venv\Scripts\python.exe" -r "%K%\app\requirements.txt" || goto erro
echo ok> "%K%\.atualizado"
powershell -NoProfile -Command "$s=New-Object -ComObject WScript.Shell; foreach($d in [Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs')){ $l=$s.CreateShortcut((Join-Path $d 'KZN Tools.lnk')); $l.TargetPath=$env:K+'\venv\Scripts\pythonw.exe'; $l.Arguments='\"'+$env:K+'\boot.py\"'; $l.WorkingDirectory=$env:K; $l.IconLocation=$env:K+'\app\icon.ico'; $l.Save() }" || goto erro
echo.
echo Pronto! O atalho KZN Tools esta na Area de Trabalho. Abrindo agora.
start "" "%K%\venv\Scripts\pythonw.exe" "%K%\boot.py"
timeout /t 4 >nul
exit /b 0
:erro
echo.
echo A instalacao parou. Confira a internet e rode de novo.
pause
exit /b 1

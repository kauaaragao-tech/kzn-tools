# irm https://raw.githubusercontent.com/kauaaragao-tech/kzn-tools/main/instalar.ps1 | iex
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'
$t = Join-Path $env:TEMP ('kzn-' + [guid]::NewGuid()); New-Item -ItemType Directory $t | Out-Null
Invoke-WebRequest -UseBasicParsing https://codeload.github.com/kauaaragao-tech/kzn-tools/zip/refs/heads/main -OutFile "$t\k.zip"
Expand-Archive "$t\k.zip" $t
& "$t\kzn-tools-main\Instalar no Windows.bat"
Remove-Item $t -Recurse -Force -ErrorAction SilentlyContinue

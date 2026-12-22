#!/bin/bash
# Instala o KZN Tools só para este usuário. Não pede senha de administrador.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
HOME_KZN="$HOME/Library/Application Support/KZN Tools"
trap 'echo; echo "A instalação parou. Confira a internet e rode de novo."' ERR
echo; echo "Instalando o KZN Tools. Leva de 1 a 3 minutos."; echo
[ -f "$SRC/app/server.py" ] && [ -f "$SRC/boot.py" ] || { echo "Não achei a pasta app. Descompacte o zip inteiro antes."; exit 1; }
pkill -f "$HOME_KZN/(app/server|boot).py" 2>/dev/null || true
mkdir -p "$HOME_KZN/bin"
rm -rf "$HOME_KZN/app"; cp -R "$SRC/app" "$HOME_KZN/app"; cp "$SRC/boot.py" "$HOME_KZN/boot.py"; rm -rf "$HOME_KZN/app.anterior" "$HOME_KZN/.versao-com-erro"
export UV_PYTHON_INSTALL_DIR="$HOME_KZN/python" UV_CACHE_DIR="$HOME_KZN/cache"
if [ ! -x "$HOME_KZN/bin/uv" ]; then
  echo "1/3  Baixando o instalador de componentes"
  curl -LsSf https://astral.sh/uv/install.sh | env UV_UNMANAGED_INSTALL="$HOME_KZN/bin" sh >/dev/null 2>&1
fi
[ -x "$HOME_KZN/bin/uv" ]
echo "2/3  Preparando o ambiente"
[ -x "$HOME_KZN/venv/bin/python" ] || "$HOME_KZN/bin/uv" venv -q --managed-python --python 3.12 "$HOME_KZN/venv"
echo "3/3  Baixando os motores de vídeo e imagem"
"$HOME_KZN/bin/uv" pip install -q -U --python "$HOME_KZN/venv/bin/python" -r "$HOME_KZN/app/requirements.txt"
date +%s > "$HOME_KZN/.atualizado"

APPS="/Applications"; [ -w "$APPS" ] || { APPS="$HOME/Applications"; mkdir -p "$APPS"; }
APP="$APPS/KZN Tools.app"
rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat "$SRC/app/icon.icns" > "$APP/Contents/Resources/icon.icns"
cat > "$APP/Contents/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>KZN Tools</string>
<key>CFBundleDisplayName</key><string>KZN Tools</string>
<key>CFBundleIdentifier</key><string>br.com.kznstudio.tools</string>
<key>CFBundleExecutable</key><string>kzn-tools</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.1</string>
<key>NSDownloadsFolderUsageDescription</key><string>Para salvar os arquivos que você baixar.</string>
<key>NSDesktopFolderUsageDescription</key><string>Para salvar os arquivos que você baixar.</string>
<key>NSDocumentsFolderUsageDescription</key><string>Para salvar os arquivos que você baixar.</string>
<key>NSAppleEventsUsageDescription</key><string>Para abrir a janela de escolha de pasta.</string>
</dict></plist>
P
cat > "$APP/Contents/MacOS/kzn-tools" <<'R'
#!/bin/bash
K="$HOME/Library/Application Support/KZN Tools"
export UV_PYTHON_INSTALL_DIR="$K/python" UV_CACHE_DIR="$K/cache"
nohup "$K/venv/bin/python" "$K/boot.py" >"$K/kzn-tools.log" 2>&1 </dev/null &
R
chmod +x "$APP/Contents/MacOS/kzn-tools"
trap - ERR
echo; echo "Pronto! O KZN Tools está em Aplicativos. Abrindo agora."; echo
open "$APP"

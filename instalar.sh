#!/bin/bash
# curl -fsSL https://raw.githubusercontent.com/kauaaragao-tech/kzn-tools/main/instalar.sh | bash
set -e
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
curl -fsSL https://codeload.github.com/kauaaragao-tech/kzn-tools/tar.gz/refs/heads/main | tar -xz -C "$T"
bash "$T/kzn-tools-main/Instalar no Mac.command" </dev/null

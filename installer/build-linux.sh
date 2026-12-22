#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p out/nsis
cd out/nsis
for file in nsis-common_3.11-1_all.deb nsis_3.11-1_amd64.deb; do
    curl -fsSL --retry 3 "https://deb.debian.org/debian/pool/main/n/nsis/$file" -o "$file"
done
sha256sum --check <<'DIGESTS'
103a3284c1a5356efa0aba90fdfc391c3cde8e7df8726377cef0f98471584047  nsis-common_3.11-1_all.deb
e6eb6ffb70f0df09e95dedb2d2cf55ad3c2679f7c2ae357d0c00cc4c83178690  nsis_3.11-1_amd64.deb
DIGESTS
for file in nsis-common_3.11-1_all.deb nsis_3.11-1_amd64.deb; do
    dpkg-deb -x "$file" .
done
export NSISDIR="$PWD/usr/share/nsis"
export PATH="$PWD/usr/bin:$PATH"
cd ../..
python3 installer/build.py

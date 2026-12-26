#!/usr/bin/env bash
# Ubuntu 22.04/24.04 (nativo o WSL2). Uso: scripts/build_apk.sh [debug|release]
set -euo pipefail
MODE="${1:-debug}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
sudo apt-get update
sudo apt-get install -y git zip unzip openjdk-17-jdk python3-pip python3-venv autoconf libtool libtool-bin \
  pkg-config zlib1g-dev libncurses-dev cmake libffi-dev libssl-dev automake autopoint gettext \
  libltdl-dev patch build-essential rsync
# En WSL, compilar dentro de Linux: en /mnt/c es muy lento y falla por permisos
WORK="$HOME/cybertool-build"
mkdir -p "$WORK"
rsync -a --delete --exclude .buildozer --exclude .venv --exclude bin "$ROOT/" "$WORK/"
python3 -m venv "$HOME/.cybertool-venv"
source "$HOME/.cybertool-venv/bin/activate"
pip install --upgrade pip
pip install buildozer==1.6.0 "cython>=3.0,<3.1" setuptools
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
cd "$WORK"
buildozer android "$MODE"
mkdir -p "$ROOT/releases"
cp bin/*.apk "$ROOT/releases/"
echo "APK en $ROOT/releases/"

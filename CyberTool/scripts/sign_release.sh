#!/usr/bin/env bash
# Crea (una vez) tu clave y compila release. La clave queda FUERA del proyecto: no la compartas.
set -euo pipefail
KEY="${KEYSTORE:-$HOME/cybertool-release.keystore}"
[ -f "$KEY" ] || keytool -genkeypair -v -keystore "$KEY" -alias cybertool -keyalg RSA -keysize 4096 -validity 10000
read -rsp "Contraseña de la clave: " PASS; echo
export P4A_RELEASE_KEYSTORE="$KEY" P4A_RELEASE_KEYALIAS=cybertool
export P4A_RELEASE_KEYSTORE_PASSWD="$PASS" P4A_RELEASE_KEYALIAS_PASSWD="$PASS"
"$(dirname "$0")/build_apk.sh" release

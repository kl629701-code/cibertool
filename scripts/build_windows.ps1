# Requiere WSL2 con Ubuntu:  wsl --install -d Ubuntu   (una vez, como administrador, y reiniciar)
$root = (Resolve-Path "$PSScriptRoot\..").Path
$linux = (wsl wslpath -a ($root -replace '\\','/')).Trim()
wsl bash "$linux/scripts/build_apk.sh" debug

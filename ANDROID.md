# CyberTool en Android

**Estado: código preparado; el APK todavía no se compiló ni se probó en un teléfono.**

## Obtener el APK
### A) GitHub Actions (sin instalar nada)
1. Creá un repositorio (puede ser privado) y subí **el contenido** de esta carpeta, incluida `.github/`.
   Con Git: `git init -b main && git add . && git commit -m CyberTool && git remote add origin URL && git push -u origin main`.
2. Pestaña **Actions** → *Compilar APK*. La primera vez puede superar los 30 minutos (estimación).
3. Si termina en verde, descargá el artefacto `CyberTool-debug`. Si falla, copiá el error del paso en rojo.

### B) En tu PC
- Windows: `wsl --install -d Ubuntu`, reiniciar y ejecutar `scripts\build_windows.ps1`.
- Ubuntu: `scripts/build_apk.sh`. Necesita internet y unos 15 GB libres.
- El APK queda en `releases/`.

### Release firmado
`scripts/sign_release.sh` crea una clave en tu carpeta personal. Guardala con copia de seguridad y no la subas.

`buildozer.spec` acepta automáticamente las licencias del SDK (`android.accept_sdk_license`); revisalas antes.
Buildozer descarga SDK y NDK r28c de Google; usb-serial-for-android llega desde JitPack (su canal oficial).
Los puentes nativos están en Java; no se usa Kotlin porque no hacía falta.

## Instalar
Copiá el APK al teléfono, abrilo y permití "instalar apps de origen desconocido" para ese gestor.
O con cable: `adb install -r releases/*.apk`.

## Uso
- Arranca en **Modo real**. La simulación es opcional y sus resultados dicen `[SIM]`.
- Wi-Fi y BLE piden permisos al usarlos. Activá ubicación para escanear.
- BLE: dirección; lectura `MAC;uuid`; escritura `MAC;uuid;hex`.
- USB (cable OTG): "Listar puertos", después `/dev/bus/usb/001/002;115200;texto`.
- ESP32: cargar `docs/esp32/cybertool_gpio.ino`; en GPIO escribir `puerto;pin`.
- IR: `NEC;0x04;0x08`.
- Archivos exportados: `Android/data/org.cybertool.cybertool/files/` (accesible conectando el teléfono a la PC).

## Implementado (sin probar en dispositivo)
Wi-Fi (escaneo, canales, ping, historial), IP/DNS/puerta de enlace, BLE (escaneo, emparejados, GATT, lectura,
escritura), USB serie, RFID por lector serie, ESP32 por USB, NFC NDEF (leer y escribir), emisión IR,
detección de RTL-SDR/HackRF, puertos de equipos propios, historial, informes y registro de errores.

## Pendiente
- Descubrimiento Bluetooth Classic, lista de dispositivos conectados y activar Bluetooth desde la app.
- ESP32 por Wi-Fi o BLE dedicado; recepción SDR; aprendizaje IR; periféricos IR externos.
- Inventario LAN en Android 10+ (el sistema bloquea ARP; en 7–9 `arp` puede no existir).
- Pantalla de configuración, iconos, compartir archivos y almacenamiento cifrado del token del router
  (la API de router usa variables de entorno, que en Android no se pueden definir).
- Estado de hardware en vivo en el panel (hay comprobación en "Motores y adaptadores").
- Olvidar dispositivos Bluetooth (se hace en Ajustes).
- Se conserva la estructura de carpetas existente para no romper las importaciones.

## Informe de pruebas
| Prueba | Resultado |
|---|---|
| Unitarias (27), en Linux con Python 3.12 | Pasan |
| Compilación de los puentes Java (android.jar API 23, firmas de usb-serial simuladas) | Compilan |
| Interfaz de escritorio bajo Xvfb | Abre |
| Compilación del APK | **No ejecutada** (sin acceso a SDK, NDK ni Gradle) |
| Instalación, inicio, permisos, Wi-Fi, BLE, USB, NFC, IR, consumo | **No ejecutadas** |

## Compatibilidad
Objetivo: minSdk 24, targetSdk 34, arm64-v8a y armeabi-v7a.

| Android | Permisos para escanear | Probado |
|---|---|---|
| 7, 8, 9 | ubicación + Bluetooth | No |
| 10, 11 | ubicación precisa + Bluetooth | No |
| 12, 13, 14 | ubicación + BLUETOOTH_SCAN/CONNECT | No |
| 15 y posteriores | igual (modo compatibilidad targetSdk 34) | No |

## Lista de control en el teléfono
Abrir y cerrar · negar y conceder permisos · Wi-Fi · BLE · GATT en un equipo propio · USB · NFC · IR ·
girar la pantalla · dejar monitoreo 10 minutos y revisar batería.

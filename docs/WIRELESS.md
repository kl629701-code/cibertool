# Diagnóstico inalámbrico de CyberTool

Solo para redes y equipos propios, laboratorios o auditorías con autorización escrita.

## 1. Análisis del proyecto previo
- Kivy, módulos autodescubiertos en `modules/`, acceso a hardware en `hardware/`, SQLite en `database/`.
- Ya había escaneo Wi-Fi, escaneo BLE y GATT, y laboratorios simulados. Se conservan.
- Fallos corregidos: `nmcli` escapa los `:` y agrega ` MHz` (no se leía ninguna red real);
  `netsh` en español se decodificaba mal y solo quedaba un BSSID por SSID; la puerta de enlace no se
  detectaba en Windows en español; `bluetoothctl paired-devices` no existe en BlueZ nuevo.
- Estrategia: paquete independiente y una pantalla nueva, reutilizando el escáner existente.

## 2. Herramientas (repositorios revisados el 26/12/2026)
| Herramienta | Último commit | Licencia | Integración | Plataforma / requisitos |
|---|---|---|---|---|
| Kismet | 2026-12-25 | GPL-2.0 | API local, solo lectura | Servidor Linux/macOS/WSL; captura en modo monitor |
| Aircrack-ng | 2026-10-09 | GPL-2.0 | Importa CSV de airodump-ng | La captura necesita adaptador con modo monitor y root |
| Bettercap | 2026-12-26 | GPL-3.0 | API local, solo GET | Multiplataforma; root para capturar |
| Wifite | 2019-03-29 | GPL-2.0 | Excluida: crackeo | Kali/Parrot |
| PyShark | 2026-03-22 | MIT | Se llama a tshark directo | tshark; no requiere radio para archivos |
| BlueToolkit | 2026-08-23 | CC BY-NC-SA 4.0 | Excluida: exploits, uso no comercial | Debian/Ubuntu, hardware |
| bluescan (fork decentL) | 2020-12-11 | GPL-3.0 | Excluida: abandonada | Linux |
| Caeruleus | 2026-12-02 | Apache-2.0 | `assess check-auth` con autorización, o importar JSON | Linux, BlueZ |
| Btlejack | 2023-10-04 | MIT | Excluida: jamming y secuestro | micro:bit |
| buds-audit | 2026-07-13 | MIT | Importa JSON de `--assess` | Linux; auriculares con chip Airoha |
| ESP32 Marauder | 2026-12-22 | MIT | Solo comando `info` (adaptador, sin botón en pantalla) | ESP32 por USB |

En Android solo sirven las importaciones de archivos; el escaneo usa las API del sistema.
No se copió código de terceros. Si distribuís las herramientas junto con la app, revisá sus licencias.

## 3. Arquitectura (`wireless_diagnostics/`)
- `engines/`: interfaz `Engine` y un adaptador por herramienta. Para desactivar uno, crear `engines.json`
  en la carpeta de datos de la app: `{"disabled": ["kismet"]}`.
- `permissions/`: autorización por dirección exacta, vence a los 10 minutos.
- `hardware/`: sistema, privilegios, adaptadores y herramientas.
- `wifi/`, `bluetooth/`: reglas. `risk_analysis/`: modelo de hallazgos. `reports/`: JSON, CSV, HTML.
- `service.py`: fachada sin Kivy. Interfaz en `ui/wireless_screen.py`; pruebas en `tests/test_wireless.py`.

## 4. Instalación
- **Windows:** abrir `ejecutar.bat`. Para el escaneo, activar Wi-Fi/Bluetooth y el permiso de ubicación.
  Opcional: Wireshark (agregar su carpeta al PATH para tener `tshark`).
- **Linux:** `pip install -r requirements.txt`; `sudo apt install network-manager bluez tshark`.
  SDP necesita `sdptool`. No ejecutes toda la app como root.
- **Kismet:** definir `KISMET_API_KEY` (y `KISMET_URL` si cambia el puerto, siempre en 127.0.0.1).
- **Bettercap:** `api.rest on` en 127.0.0.1; definir `BETTERCAP_USER` y `BETTERCAP_PASS`.
- **Pruebas:** `python -m unittest discover -s tests -t .`

## 5. Uso seguro
1. Escribí tus SSID (y BSSID). Las redes ajenas quedan como informativas.
2. Panel Wi-Fi → Diagnóstico. Panel Bluetooth → Diagnóstico.
3. Para probar un equipo tuyo, tocá el dispositivo de la lista → Prueba activa BT → confirmar.
4. Para analizar una captura autorizada, pegá la ruta del `.pcapng` → Importar archivo.
5. Exportar informe (carpeta `informes` de los datos de la app). Contiene MAC y nombres: guardalo con cuidado.

## 6. Limitaciones y hardware
- Un adaptador común alcanza para listar redes y BLE. Capturar tramas 802.11 requiere modo monitor
  (habitualmente Linux y un adaptador compatible); la app no activa ese modo ni captura.
- No evalúa WPS ni la fortaleza de claves, y no busca CVE automáticamente: los CVE aparecen solo
  al importar resultados de buds-audit.
- La ocupación cuenta redes, no mide tiempo de aire ni interferencia.
- Windows: sin descubrimiento Classic ni SDP; la señal Wi-Fi es un porcentaje.
- Android: Wi-Fi y BLE usan puentes nativos (ver ANDROID.md, sin probar en dispositivo); Classic no.
- PDF: no incluido; abrí el HTML en el navegador e imprimí a PDF.
- Las propiedades GATT y un servicio DFU visible no confirman una vulnerabilidad.

# CyberTool Python (versión 0.1)

Para aprendizaje y pruebas sobre equipos propios o con autorización.

## Instalar y ejecutar (Python 3.10 a 3.14; 3.15 todavía no)
En Windows alcanza con abrir `ejecutar.bat`: crea el entorno e instala lo necesario.
Windows (PowerShell):

    py -3.12 -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python main.py

Linux:

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python main.py

Pruebas: `python -m unittest discover -s tests -t .`

## APK Android
Ver [docs/ANDROID.md](docs/ANDROID.md): compilación, permisos, funciones, pendientes y pruebas. La tabla siguiente describe el escritorio.

## Estado de cada módulo
| Módulo | Simulado | Real (escritorio) |
|---|---|---|
| Bluetooth | sí | ver abajo |
| USB / UART | sí | listar y leer |
| RFID | sí | lector serie de texto, 9600 baudios |
| GPIO | sí | Raspberry Pi |
| Auditoría | sí | puertos de este equipo |
| Wi-Fi avanzado | sí | ver abajo |
| NFC, IR, Radio | sí | pendiente |

### Bluetooth y BLE
- **Buscar dispositivos**: real con `bleak`. Si escribís algo en el campo, filtra por nombre o dirección. Guarda un historial y muestra cuánto subió o bajó el RSSI desde el último escaneo.
- **Historial de señal** y **Diagnóstico de saturación**: calculados sobre ese historial (cantidad de equipos distintos, variación de señal). El escaneo BLE no mide todo el espectro 2,4 GHz; para eso hace falta un analizador o SDR aparte, así que el diagnóstico lo aclara en vez de inventar ese dato.
- **Dispositivos emparejados (SO)**: real en Windows (PowerShell) y Linux (`bluetoothctl`); no soportado en macOS/Android desde esta app de escritorio.
- **Olvidar dispositivo emparejado**: real en Linux (`bluetoothctl remove`). En Windows no se puede por línea de comandos sin permisos de administrador, así que abre directamente los Ajustes de Bluetooth para hacerlo ahí.
- **Explorar / leer / escribir característica GATT**: real con `bleak`, solo con dispositivos tuyos. Para leer o escribir, escribí `direccion;uuid` o `direccion;uuid;valor_en_hex`.
- **Exportar historial a CSV**: guarda `bluetooth_historial.csv` en la carpeta donde corriste el programa.
- **Laboratorio de interferencias**: igual que en Wi-Fi, siempre son números simulados (pérdida de señal, desconexiones), nunca interferencia real sobre dispositivos ajenos. Mismos controles: iniciar, pausar/reanudar, ver resultados y emergencia.
- No implementado, a propósito: desconexión forzada de equipos de terceros, ataques de desautenticación y bloqueo de señal.

### Wi-Fi avanzado (módulo ampliado)
- **Escaneo pasivo**: SSID, BSSID, canal, frecuencia calculada/entregada, banda y RSSI en porcentaje del SO. Windows `netsh`; Linux `nmcli`/NetworkManager. La frecuencia de Windows se deriva del canal conocido; el porcentaje no se convierte a dBm. Banda 6 GHz se informa cuando el backend entrega frecuencia; algunos controladores no la exponen.
- **Canales y saturación**: resumen por canal/banda y sugerencia heurística del menos ocupado entre 1/6/11 en 2.4 GHz. Cuenta redes detectadas, no mide uso real del canal ni interferencia RF.
- **Conectividad**: cuatro pings de una muestra de latencia, pérdida observada y jitter aproximado (máximo-mínimo). No equivale a throughput ni calidad de radio.
- **Panel/radar**: visualización textual de redes, niveles de señal y ocupación. Radar gráfico animado aún no implementado.
- **Monitoreo continuo**: escanea cada 8 segundos y mantiene historial en memoria durante la sesión; detenerlo desde el botón correspondiente. Historial de señal y exportación CSV.
- **Inventario LAN**: lectura ARP local, IP/MAC y búsqueda DNS inversa del nombre. ARP es incompleto, no descubre necesariamente todos los clientes. Fabricante/OUI no se inventa si no hay base de datos local.
- **Administración de router**: capa REST configurable para router/gateway propio. Define `CYBERTOOL_ROUTER_API_URL` y `CYBERTOOL_ROUTER_API_TOKEN`. El adaptador espera `GET /clients`, `GET /acl`, `POST /acl`, `POST /clients/{mac}/pause` y `POST /clients/{mac}/resume`. Es un contrato de integración, no una API universal: hay que adaptar endpoints al firmware/modelo y probarlo en laboratorio. La app confirma las acciones sensibles antes de ejecutarlas. No se conecta si la API no está configurada.
- **Laboratorio de resiliencia**: simula baseline/congestión/recuperación con latencia, pérdida, throughput y estabilidad ficticios; permite iniciar, pausar, reanudar, comparar, exportar CSV y parada de emergencia. No crea interferencia RF ni tráfico externo. Para generar tráfico de prueba real y aislado se necesita integrar un backend tipo iperf3 con servidor propio; todavía no está habilitado.
- **Android**: escaneo con `WifiManager` (pide ubicación; Android limita la frecuencia).
- **No implementado**: acceso directo a APIs particulares de routers sin configuración, gráficos interactivos, fabricante OUI, escaneo Wi-Fi nativo Android/iOS, tráfico real de laboratorio y medición RF/ocupación espectral.

### API de router: contrato de integración
La API debe devolver JSON. `GET /clients` puede responder un array o `{ "clients": [...] }`. Los clientes pueden incluir `ip`, `mac`, `name` y `status`. La app envía Bearer token. No guardes credenciales en el código ni uses endpoints de un router que no administrás. Recomendado: token de privilegios mínimos, HTTPS y red de laboratorio.

## Instalación y diagnóstico Wi-Fi
1. Instala requisitos de CyberTool y ejecuta `python main.py`.
2. En Windows, verifica que el adaptador esté activo y `netsh wlan show networks mode=bssid` funcione.
3. En Linux, instala NetworkManager y verifica `nmcli dev wifi list`.
4. Selecciona **Modo real** para escaneo, ping y tabla ARP. Simulación genera datos de ejemplo identificados como `[SIM]`.
5. En el panel Wi-Fi, ejecuta escaneo/diagnóstico. Monitoreo se inicia y detiene manualmente.
6. Para administración de router, configura URL/token de la API compatible, consulta dispositivos y confirma cada pausa/reanudación.
7. Laboratorio siempre simulado; exportaciones se guardan en el directorio actual como `wifi_diagnostico.csv` o `wifi_laboratorio.csv`.

## Conectar hardware
- ESP32 / Arduino: cable USB de datos; en Linux sumar el usuario al grupo `dialout`.
- UART directa: cruzar TX con RX, unir GND y respetar 3,3 V.
- GPIO: LED con resistencia de 330 ohm entre el pin BCM y GND.

## Manual de uso
1. Elegí "Modo simulación" o "Modo real" en el panel.
2. Entrá a un módulo, completá el campo si hace falta y tocá una acción.
3. Las acciones sensibles piden confirmación.
4. Desde el panel: historial, exportar, importar, respaldar e informe.
Importar agrega los registros de `export.json` (puede duplicarlos).

## Agregar un módulo
Crear `modules/nombre/__init__.py` con una subclase de `Module` y `MODULE = MiModulo()`.

## Pendiente
Backends NFC, IR y SDR, lectura/escritura de características BLE, Bluetooth en Android, iOS y animaciones.

## Diagnóstico inalámbrico (datos reales)
Botón **Diagnóstico inalámbrico** del panel. No usa el modo simulación. Instalación, herramientas, permisos,
hardware, limitaciones y ejemplos de uso seguro: [docs/WIRELESS.md](docs/WIRELESS.md).

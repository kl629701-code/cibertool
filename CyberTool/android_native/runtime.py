"""Detección de Android, clases Java y permisos en tiempo de ejecución."""
import os
import threading

_classes = {}
PRELOAD = ["org.kivy.android.PythonActivity", "android.os.Build$VERSION", "android.content.Context",
           "org.cybertool.bridge.BleBridge", "org.cybertool.bridge.UsbBridge",
           "org.cybertool.bridge.NfcBridge", "android.net.wifi.WifiManager", "java.lang.String"]


def is_android():
    return "ANDROID_ARGUMENT" in os.environ


def jclass(name):
    if name not in _classes:
        from jnius import autoclass
        _classes[name] = autoclass(name)
    return _classes[name]


def preload():
    """Llamar desde el hilo principal: los hilos de Python no encuentran las clases de la app."""
    if is_android():
        for name in PRELOAD:
            jclass(name)


def detach():
    """Obligatorio al terminar un hilo que usó Java."""
    if is_android():
        import jnius
        jnius.detach()


def activity():
    return jclass("org.kivy.android.PythonActivity").mActivity


def sdk():
    return jclass("android.os.Build$VERSION").SDK_INT


def service(name):
    return activity().getSystemService(name)


def permissions_for(feature, api):
    p = "android.permission."
    location = [p + "ACCESS_FINE_LOCATION", p + "ACCESS_COARSE_LOCATION"]
    if feature == "wifi":
        return location
    if feature == "ble_scan":
        return location + ([p + "BLUETOOTH_SCAN", p + "BLUETOOTH_CONNECT"] if api >= 31 else [])
    if feature == "ble_connect":
        return [p + "BLUETOOTH_CONNECT"] if api >= 31 else []
    raise ValueError(feature)


def require(feature):
    """Pide los permisos y espera la respuesta (usar desde un hilo de trabajo)."""
    needed = permissions_for(feature, sdk())
    if not needed:
        return
    from android.permissions import check_permission, request_permissions
    missing = [p for p in needed if not check_permission(p)]
    if missing:
        done = threading.Event()
        request_permissions(needed, lambda *_: done.set())
        done.wait(60)
    denied = [p.rsplit(".", 1)[1] for p in needed
              if not check_permission(p) and not p.endswith("COARSE_LOCATION")]
    if denied:
        raise PermissionError("Permiso denegado: " + ", ".join(denied) +
                              ". Activalo en Ajustes > Aplicaciones > CyberTool > Permisos.")

[app]
title = CyberTool
package.name = cybertool
package.domain = org.cybertool
version = 0.3.0
source.dir = .
source.include_exts = py,png,jpg,json
source.exclude_dirs = tests,.venv,bin,docs,scripts,java,.github,.buildozer
requirements = python3,kivy,pyjnius,android
orientation = portrait,landscape
fullscreen = 0

android.minapi = 24
android.ndk_api = 24
# 34: con 35, Android 15 obliga a dibujar bajo las barras del sistema
android.api = 34
android.archs = arm64-v8a, armeabi-v7a
android.permissions = INTERNET,ACCESS_NETWORK_STATE,ACCESS_WIFI_STATE,CHANGE_WIFI_STATE,ACCESS_COARSE_LOCATION,ACCESS_FINE_LOCATION,(name=android.permission.BLUETOOTH;maxSdkVersion=30),(name=android.permission.BLUETOOTH_ADMIN;maxSdkVersion=30),BLUETOOTH_SCAN,BLUETOOTH_CONNECT,NFC,TRANSMIT_IR
android.add_src = java
android.gradle_dependencies = com.github.mik3y:usb-serial-for-android:3.12.0
# Repositorio oficial de distribución de usb-serial-for-android (ver su README)
android.add_gradle_repositories = "maven { url 'https://jitpack.io' }"
android.enable_androidx = True
android.release_artifact = apk
android.debug_artifact = apk
# Acepta las licencias del SDK de Android en tu nombre; leelas en developer.android.com/studio/terms
android.accept_sdk_license = True
p4a.branch = v2026.05.09

[buildozer]
log_level = 2
warn_on_root = 1

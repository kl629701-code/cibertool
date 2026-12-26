"""Una sola interfaz BLE: puente Java en Android, bleak en escritorio."""
import asyncio

from android_native import devices, runtime


def scan(seconds=8):
    """[{address, name, type, rssi, services}]"""
    if runtime.is_android():
        return devices.ble_scan(seconds)
    from bleak import BleakScanner
    data = asyncio.run(BleakScanner.discover(timeout=seconds, return_adv=True))
    return [{"address": a.upper(), "name": d.name or adv.local_name or "(sin nombre)", "type": "BLE",
             "rssi": adv.rssi, "services": list(adv.service_uuids)} for a, (d, adv) in data.items()]


def services(address):
    if runtime.is_android():
        return devices.gatt_services(address)
    from bleak import BleakClient

    async def work():
        async with BleakClient(address) as client:
            return [{"uuid": s.uuid, "characteristics": [
                {"uuid": c.uuid, "properties": list(c.properties)} for c in s.characteristics]}
                for s in client.services]
    return asyncio.run(work())


def read(address, uuid):
    if runtime.is_android():
        return devices.gatt_read(address, uuid)
    from bleak import BleakClient

    async def work():
        async with BleakClient(address) as client:
            return bytes(await client.read_gatt_char(uuid))
    return asyncio.run(work())


def write(address, uuid, data):
    if runtime.is_android():
        return devices.gatt_write(address, uuid, data)
    from bleak import BleakClient

    async def work():
        async with BleakClient(address) as client:
            await client.write_gatt_char(uuid, data)
    asyncio.run(work())

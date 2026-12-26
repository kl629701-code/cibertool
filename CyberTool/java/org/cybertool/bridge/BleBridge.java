package org.cybertool.bridge;

import android.bluetooth.*;
import android.bluetooth.le.*;
import android.content.Context;
import java.util.*;
import java.util.concurrent.*;

/** BLE bloqueante: se llama siempre desde un hilo de trabajo, nunca desde la interfaz. */
public final class BleBridge {
    private BleBridge() {}

    private static BluetoothAdapter adapter(Context c) {
        BluetoothManager m = (BluetoothManager) c.getSystemService(Context.BLUETOOTH_SERVICE);
        BluetoothAdapter a = m == null ? null : m.getAdapter();
        if (a == null) throw new IllegalStateException("Este equipo no tiene Bluetooth");
        if (!a.isEnabled()) throw new IllegalStateException("Activá el Bluetooth y repetí");
        return a;
    }

    /** Cada fila: MAC \t nombre \t rssi \t uuid,uuid */
    public static String[] scan(Context c, int millis) throws InterruptedException {
        BluetoothLeScanner scanner = adapter(c).getBluetoothLeScanner();
        if (scanner == null) throw new IllegalStateException("Escáner BLE no disponible");
        final Map<String, String> found = new ConcurrentHashMap<>();
        final int[] failure = {0};
        ScanCallback callback = new ScanCallback() {
            @Override public void onScanResult(int type, ScanResult r) {
                ScanRecord record = r.getScanRecord();
                String name = record == null ? null : record.getDeviceName();
                StringBuilder uuids = new StringBuilder();
                if (record != null && record.getServiceUuids() != null)
                    for (Object u : record.getServiceUuids()) uuids.append(u).append(',');
                String mac = r.getDevice().getAddress();
                found.put(mac, mac + "\t" + (name == null ? "" : name.replace('\t', ' '))
                        + "\t" + r.getRssi() + "\t" + uuids);
            }
            @Override public void onScanFailed(int code) { failure[0] = code; }
        };
        ScanSettings settings = new ScanSettings.Builder()
                .setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build();
        scanner.startScan(null, settings, callback);
        try { Thread.sleep(millis); } finally { scanner.stopScan(callback); }
        if (failure[0] != 0) throw new IllegalStateException("Falló el escaneo BLE, código " + failure[0]);
        return found.values().toArray(new String[0]);
    }

    public static String[] bonded(Context c) {
        List<String> out = new ArrayList<>();
        for (BluetoothDevice d : adapter(c).getBondedDevices())
            out.add(d.getAddress() + "\t" + d.getName());
        return out.toArray(new String[0]);
    }

    private static final class Session extends BluetoothGattCallback {
        final BlockingQueue<Integer> events = new LinkedBlockingQueue<>();
        volatile byte[] value;
        volatile boolean lost;
        @Override public void onConnectionStateChange(BluetoothGatt g, int status, int state) {
            if (state == BluetoothProfile.STATE_CONNECTED && status == 0) events.add(0);
            else { lost = true; events.add(status == 0 ? -1 : status); }
        }
        @Override public void onServicesDiscovered(BluetoothGatt g, int status) { events.add(status); }
        @SuppressWarnings("deprecation")
        @Override public void onCharacteristicRead(BluetoothGatt g, BluetoothGattCharacteristic ch, int status) {
            value = ch.getValue();
            events.add(status);
        }
        @Override public void onCharacteristicWrite(BluetoothGatt g, BluetoothGattCharacteristic ch, int status) {
            events.add(status);
        }
        void await(String step) throws InterruptedException {
            Integer status = events.poll(15, TimeUnit.SECONDS);
            if (status == null) throw new IllegalStateException("Tiempo agotado: " + step);
            if (status != 0 || lost) throw new IllegalStateException("Error GATT en " + step + ": " + status);
        }
    }

    private static BluetoothGatt open(Context c, String mac, Session s) throws InterruptedException {
        BluetoothGatt gatt = adapter(c).getRemoteDevice(mac)
                .connectGatt(c, false, s, BluetoothDevice.TRANSPORT_LE);
        if (gatt == null) throw new IllegalStateException("No se pudo iniciar la conexión");
        try {
            s.await("conexión");
            if (!gatt.discoverServices()) throw new IllegalStateException("No se pudo explorar");
            s.await("servicios");
        } catch (RuntimeException | InterruptedException e) {
            gatt.close();
            throw e;
        }
        return gatt;
    }

    private static BluetoothGattCharacteristic find(BluetoothGatt g, String uuid) {
        for (BluetoothGattService s : g.getServices()) {
            BluetoothGattCharacteristic ch = s.getCharacteristic(UUID.fromString(uuid));
            if (ch != null) return ch;
        }
        throw new IllegalArgumentException("El dispositivo no tiene la característica " + uuid);
    }

    /** Cada fila: servicio \t característica \t propiedades (máscara) */
    public static String[] services(Context c, String mac) throws InterruptedException {
        BluetoothGatt g = open(c, mac, new Session());
        try {
            List<String> out = new ArrayList<>();
            for (BluetoothGattService s : g.getServices()) {
                out.add(s.getUuid() + "\t\t0");
                for (BluetoothGattCharacteristic ch : s.getCharacteristics())
                    out.add(s.getUuid() + "\t" + ch.getUuid() + "\t" + ch.getProperties());
            }
            return out.toArray(new String[0]);
        } finally { g.disconnect(); g.close(); }
    }

    private static String hex(byte[] data) {
        StringBuilder b = new StringBuilder();
        if (data != null) for (byte x : data) b.append(String.format("%02x", x & 255));
        return b.toString();
    }

    @SuppressWarnings("deprecation")
    public static String read(Context c, String mac, String uuid) throws InterruptedException {
        Session s = new Session();
        BluetoothGatt g = open(c, mac, s);
        try {
            if (!g.readCharacteristic(find(g, uuid))) throw new IllegalStateException("Lectura rechazada");
            s.await("lectura");
            return hex(s.value);
        } finally { g.disconnect(); g.close(); }
    }

    @SuppressWarnings("deprecation")
    public static void write(Context c, String mac, String uuid, String hexValue) throws InterruptedException {
        if (hexValue.length() == 0 || hexValue.length() % 2 != 0 || hexValue.length() > 40)
            throw new IllegalArgumentException("Valor hexadecimal de 1 a 20 bytes");
        byte[] data = new byte[hexValue.length() / 2];
        for (int i = 0; i < data.length; i++)
            data[i] = (byte) Integer.parseInt(hexValue.substring(2 * i, 2 * i + 2), 16);
        Session s = new Session();
        BluetoothGatt g = open(c, mac, s);
        try {
            BluetoothGattCharacteristic ch = find(g, uuid);
            ch.setValue(data);
            if (!g.writeCharacteristic(ch)) throw new IllegalStateException("Escritura rechazada");
            s.await("escritura");
        } finally { g.disconnect(); g.close(); }
    }
}

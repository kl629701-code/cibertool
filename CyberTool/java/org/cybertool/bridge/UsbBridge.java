package org.cybertool.bridge;

import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.hardware.usb.*;
import android.os.Build;
import com.hoho.android.usbserial.driver.UsbSerialDriver;
import com.hoho.android.usbserial.driver.UsbSerialPort;
import com.hoho.android.usbserial.driver.UsbSerialProber;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.*;

/** Puerto serie por USB Host con usb-serial-for-android. */
public final class UsbBridge {
    private UsbBridge() {}

    private static UsbManager manager(Context c) {
        UsbManager m = (UsbManager) c.getSystemService(Context.USB_SERVICE);
        if (m == null) throw new IllegalStateException("Este equipo no admite USB Host");
        return m;
    }

    /** Cada fila: nombre \t vendor \t product \t driver serie (o vacío) */
    public static String[] devices(Context c) {
        List<String> out = new ArrayList<>();
        for (UsbDevice d : manager(c).getDeviceList().values()) {
            UsbSerialDriver driver = UsbSerialProber.getDefaultProber().probeDevice(d);
            out.add(d.getDeviceName() + "\t" + d.getVendorId() + "\t" + d.getProductId() + "\t"
                    + (driver == null ? "" : driver.getClass().getSimpleName()));
        }
        return out.toArray(new String[0]);
    }

    /** Escribe (si hay texto) y lee durante millis. Pide permiso USB si hace falta. */
    public static String exchange(Context c, String name, int baud, String text, int millis)
            throws IOException, InterruptedException {
        UsbManager m = manager(c);
        UsbDevice device = m.getDeviceList().get(name);
        if (device == null) throw new IOException("No hay un dispositivo USB llamado " + name);
        UsbSerialDriver driver = UsbSerialProber.getDefaultProber().probeDevice(device);
        if (driver == null) throw new IOException("Adaptador serie no soportado");
        if (!m.hasPermission(device)) {
            Intent intent = new Intent("org.cybertool.USB_PERMISSION").setPackage(c.getPackageName());
            int flags = Build.VERSION.SDK_INT >= 31 ? 0x02000000 /* FLAG_MUTABLE */ : 0;
            m.requestPermission(device, PendingIntent.getBroadcast(c, 0, intent, flags));
            for (int i = 0; i < 100 && !m.hasPermission(device); i++) Thread.sleep(200);
            if (!m.hasPermission(device)) throw new IOException("Permiso USB no concedido");
        }
        UsbDeviceConnection connection = m.openDevice(device);
        if (connection == null) throw new IOException("No se pudo abrir el dispositivo");
        UsbSerialPort port = driver.getPorts().get(0);
        try {
            port.open(connection);
            port.setParameters(baud, 8, UsbSerialPort.STOPBITS_1, UsbSerialPort.PARITY_NONE);
            if (text.length() > 0) port.write((text + "\n").getBytes("UTF-8"), 2000);
            ByteArrayOutputStream received = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096];
            long end = System.currentTimeMillis() + millis;
            while (System.currentTimeMillis() < end && received.size() < 16000) {
                int n = port.read(buffer, 250);
                if (n > 0) received.write(buffer, 0, n);
            }
            return received.toString("UTF-8");
        } finally {
            try { port.close(); } catch (IOException ignored) { connection.close(); }
        }
    }
}

package org.cybertool.bridge;

import android.app.Activity;
import android.nfc.*;
import android.nfc.tech.*;
import java.nio.charset.Charset;
import java.util.concurrent.*;

/** Lectura y escritura NDEF en modo lector. No intenta acceder a sectores protegidos. */
public final class NfcBridge {
    private NfcBridge() {}

    private static NfcAdapter adapter(Activity a) {
        NfcAdapter n = NfcAdapter.getDefaultAdapter(a);
        if (n == null) throw new IllegalStateException("Este equipo no tiene NFC");
        if (!n.isEnabled()) throw new IllegalStateException("Activá NFC en los ajustes");
        return n;
    }

    /** text == null: solo lee. Espera una etiqueta hasta 20 s. */
    public static String tag(Activity activity, final String text) throws Exception {
        NfcAdapter nfc = adapter(activity);
        final BlockingQueue<Tag> tags = new LinkedBlockingQueue<>();
        nfc.enableReaderMode(activity, new NfcAdapter.ReaderCallback() {
            @Override public void onTagDiscovered(Tag tag) { tags.add(tag); }
        }, NfcAdapter.FLAG_READER_NFC_A | NfcAdapter.FLAG_READER_NFC_B
                | NfcAdapter.FLAG_READER_NFC_F | NfcAdapter.FLAG_READER_NFC_V, null);
        try {
            Tag tag = tags.poll(20, TimeUnit.SECONDS);
            if (tag == null) throw new IllegalStateException("No se acercó ninguna etiqueta");
            return text == null ? describe(tag) : write(tag, text);
        } finally { nfc.disableReaderMode(activity); }
    }

    private static String describe(Tag tag) throws Exception {
        StringBuilder out = new StringBuilder("UID: ");
        for (byte b : tag.getId()) out.append(String.format("%02X", b & 255));
        out.append("\nTecnologías:");
        for (String t : tag.getTechList()) out.append(' ').append(t.substring(t.lastIndexOf('.') + 1));
        Ndef ndef = Ndef.get(tag);
        NdefMessage message = ndef == null ? null : ndef.getCachedNdefMessage();
        if (ndef != null) out.append("\nNDEF: ").append(ndef.getType()).append(", ")
                .append(ndef.getMaxSize()).append(" bytes, escribible: ").append(ndef.isWritable());
        if (message != null)
            for (NdefRecord r : message.getRecords())
                out.append("\nRegistro: ").append(new String(r.getPayload(), Charset.forName("UTF-8")));
        return out.toString();
    }

    private static String write(Tag tag, String text) throws Exception {
        byte[] body = text.getBytes("UTF-8");
        byte[] payload = new byte[body.length + 3];
        payload[0] = 2; payload[1] = 'e'; payload[2] = 's';
        System.arraycopy(body, 0, payload, 3, body.length);
        NdefMessage message = new NdefMessage(new NdefRecord[]{
                new NdefRecord(NdefRecord.TNF_WELL_KNOWN, NdefRecord.RTD_TEXT, new byte[0], payload)});
        Ndef ndef = Ndef.get(tag);
        if (ndef == null) throw new IllegalStateException("La etiqueta no está formateada como NDEF");
        ndef.connect();
        try {
            if (!ndef.isWritable()) throw new IllegalStateException("Etiqueta protegida contra escritura");
            if (message.toByteArray().length > ndef.getMaxSize()) throw new IllegalStateException("Texto demasiado largo");
            ndef.writeNdefMessage(message);
            return "Escrito: " + text;
        } finally { ndef.close(); }
    }
}

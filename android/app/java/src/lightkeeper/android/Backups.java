package lightkeeper.android;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.*;
import android.os.storage.StorageManager;
import java.io.*;
import java.util.*;

/** Gives the parts of the backup to the app that the player sends them to, and to nobody else. A part is not a file: it is made while it is read. */
public final class Backups extends ContentProvider {
    private static final String AUTHORITY = "lightkeeper.android.backup";
    private static Handler reader;
    static File place(Context c) { return new File(c.getFilesDir(), "backup/list.txt"); }
    static ArrayList<Uri> uris(Backup b, int first, int last) {
        ArrayList<Uri> l = new ArrayList<>();
        for (int i = first; i <= last; i++) l.add(new Uri.Builder().scheme("content").authority(AUTHORITY).appendPath(b.id).appendPath("" + i).appendPath(b.name(i)).build());
        return l;
    }
    private Backup of(Uri u) throws FileNotFoundException {
        Backup b = Backup.load(place(getContext()));
        if (b == null || u.getPathSegments().size() != 3 || !b.id.equals(u.getPathSegments().get(0))) throw new FileNotFoundException("this backup is no longer there");
        return b;
    }
    private static int part(Uri u, Backup b) throws FileNotFoundException {
        try { int n = Integer.parseInt(u.getPathSegments().get(1)); if (n >= 1 && n <= b.parts()) return n; } catch (NumberFormatException e) { /* below */ }
        throw new FileNotFoundException();
    }
    @Override public boolean onCreate() { return true; }
    @Override public String getType(Uri u) { return "application/octet-stream"; }
    @Override public String[] getStreamTypes(Uri u, String filter) { return null; }
    @Override public ParcelFileDescriptor openFile(Uri u, String mode) throws FileNotFoundException {
        if (!"r".equals(mode)) throw new FileNotFoundException("only to read");
        Backup b = of(u);
        final Backup.Reader r = b.new Reader(part(u, b), true);
        synchronized (Backups.class) { if (reader == null) { HandlerThread t = new HandlerThread("backup"); t.start(); reader = new Handler(t.getLooper()); } }
        ProxyFileDescriptorCallback back = new ProxyFileDescriptorCallback() {
            @Override public long onGetSize() { return r.size(); }
            @Override public int onRead(long offset, int size, byte[] data) throws android.system.ErrnoException {
                try { return offset >= r.size() ? 0 : r.read(offset, data, size); }
                catch (IOException e) { Files.note(new File(getContext().getFilesDir(), "state/overlay.txt"), "backup: " + e.getMessage()); throw new android.system.ErrnoException("read", android.system.OsConstants.EIO); }
            }
            @Override public void onRelease() { try { r.close(); } catch (IOException e) { /* only read */ } }
        };
        try {
            return (ParcelFileDescriptor) StorageManager.class.getMethod("openProxyFileDescriptor", int.class, ProxyFileDescriptorCallback.class, Handler.class)
                .invoke(getContext().getSystemService(Context.STORAGE_SERVICE), ParcelFileDescriptor.MODE_READ_ONLY, back, reader);
        } catch (ReflectiveOperationException e) { throw new FileNotFoundException("" + (e.getCause() != null ? e.getCause() : e)); }
    }
    @Override public Cursor query(Uri u, String[] columns, String s, String[] a, String o) {
        try {
            Backup b = of(u);
            int n = part(u, b);
            if (columns == null) columns = new String[] { "_display_name", "_size" };
            MatrixCursor m = new MatrixCursor(columns);
            Object[] row = new Object[columns.length];
            for (int i = 0; i < row.length; i++) row[i] = columns[i].equals("_display_name") ? b.name(n) : columns[i].equals("_size") ? (Object) b.new Reader(n, true).size() : columns[i].equals("mime_type") ? getType(u) : null;
            m.addRow(row);
            return m;
        } catch (FileNotFoundException e) { return null; }
    }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String s, String[] a) { return 0; }
    @Override public int update(Uri u, ContentValues v, String s, String[] a) { return 0; }
}

package lightkeeper.android;

import android.content.*;
import android.database.*;
import android.net.Uri;
import android.os.*;
import android.os.storage.StorageManager;
import java.io.*;
import java.util.*;

/** For apps that one can only share with (Cloud.java): gives them the parts of the backup, and nobody else. A part is not a file: it is made while it is read. */
public final class Backups extends ContentProvider {
    private static final String AUTHORITY = "lightkeeper.android.backup";
    private static Handler reader;
    /** What Copier.java wants to know: how much of each part has been read, how many are open, and when the last bit was read. */
    static final Map<Integer, Long> far = new java.util.concurrent.ConcurrentHashMap<>();
    static final java.util.concurrent.atomic.AtomicInteger open = new java.util.concurrent.atomic.AtomicInteger();
    static volatile long last;
    static volatile boolean stop;
    static ArrayList<Uri> uris(Backup b, Cloud to, int first, int last) {
        ArrayList<Uri> l = new ArrayList<>();
        for (int i = first; i <= last; i++) l.add(new Uri.Builder().scheme("content").authority(AUTHORITY).appendPath(b.id).appendPath("" + i).appendPath(b.name(i)).appendQueryParameter("to", to.id).build());
        return l;
    }
    private Backup of(Uri u) throws FileNotFoundException {
        Backup b = Backup.load(new Files(getContext()).list(to(u)), to(u).most);
        if (b == null || u.getPathSegments().size() != 3 || !b.id.equals(u.getPathSegments().get(0))) throw new FileNotFoundException("this backup is no longer there");
        return b;
    }
    private static Cloud to(Uri u) { return Cloud.of(u.getQueryParameter("to")); }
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
        final int n = part(u, b);
        final String key = to(u).key(b);
        final Backup.Reader r = b.new Reader(n, true);
        synchronized (Backups.class) { if (reader == null) { HandlerThread t = new HandlerThread("backup"); t.start(); reader = new Handler(t.getLooper()); } }
        ProxyFileDescriptorCallback back = new ProxyFileDescriptorCallback() {
            @Override public long onGetSize() { return r.size(); }
            @Override public int onRead(long offset, int size, byte[] data) throws android.system.ErrnoException {
                try {
                    if (stop) throw new IOException("stopped");
                    if (offset >= r.size()) return 0;
                    last = SystemClock.elapsedRealtime();
                    int k = r.read(offset, data, size);
                    Long before = far.get(n);
                    if (before == null || before < offset + k) far.put(n, offset + k);
                    if (offset + k == r.size()) Copier.wrote(getContext(), key, n, null);  // the app has read it to the end
                    return k;
                }
                catch (IOException e) { Files.note(new File(getContext().getFilesDir(), "state/overlay.txt"), "backup: " + e.getMessage()); throw new android.system.ErrnoException("read", android.system.OsConstants.EIO); }
            }
            @Override public void onRelease() { open.decrementAndGet(); last = SystemClock.elapsedRealtime(); try { r.close(); } catch (IOException e) { /* only read */ } }
        };
        try {
            ParcelFileDescriptor f = (ParcelFileDescriptor) StorageManager.class.getMethod("openProxyFileDescriptor", int.class, ProxyFileDescriptorCallback.class, Handler.class)
                .invoke(getContext().getSystemService(Context.STORAGE_SERVICE), ParcelFileDescriptor.MODE_READ_ONLY, back, reader);
            open.incrementAndGet();
            last = SystemClock.elapsedRealtime();
            return f;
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

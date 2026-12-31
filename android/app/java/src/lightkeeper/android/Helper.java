package lightkeeper.android;

import android.content.*;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import java.io.*;
import moe.shizuku.api.BinderContainer;

/**
 * Shizuku: an app that the player installs and starts himself, on the phone, and that runs commands for other apps with the rights of Android's own debugging.
 * Those may read Android/data, which no app may since Android 11. It asks the player whether Lightkeeper may use it. It gives its binder to this
 * provider when the app starts, or when it starts itself; only the system and the shell can call that. The calls are those of the Shizuku API 13.
 */
public final class Helper extends ContentProvider implements Files.Source {
    static final String APP = "moe.shizuku.privileged.api";
    static final int ABSENT = 0, STOPPED = 1, ASKS = 2, READY = 3;
    interface Answer { void allowed(boolean yes); }
    private static final String SERVICE = "moe.shizuku.server.IShizukuService", CLIENT = "moe.shizuku.server.IShizukuApplication", PROCESS = "moe.shizuku.server.IRemoteProcess";
    private static volatile IBinder shizuku;
    private static volatile Answer answer;
    /** What Shizuku tells us: that we are known to it, and what the player has answered. */
    private static final Binder ME = new Binder() {
        @Override protected boolean onTransact(int code, Parcel in, Parcel out, int flags) throws RemoteException {
            if (code == 3) {  // dispatchRequestPermissionResult
                in.enforceInterface(CLIENT);
                in.readInt();
                Bundle b = in.readInt() != 0 ? Bundle.CREATOR.createFromParcel(in) : new Bundle();
                Answer a = answer;
                answer = null;
                if (a != null) a.allowed(b.getBoolean("shizuku:request-permission-reply-allowed", false));
                return true;
            }
            return code == 2 || super.onTransact(code, in, out, flags);  // bindApplication: nothing that we need
        }
    };
    static { ME.attachInterface(null, CLIENT); }

    private interface Args { void write(Parcel to); }
    /** One call; what comes back is behind the exception, if there is none. */
    private static Parcel call(IBinder to, String type, int code, Args args) throws IOException {
        Parcel in = Parcel.obtain(), out = Parcel.obtain();
        try {
            in.writeInterfaceToken(type);
            if (args != null) args.write(in);
            if (!to.transact(code, in, out, 0)) throw new IOException("this version of Shizuku does not know that");
            out.readException();
            return out;
        } catch (RemoteException e) { out.recycle(); throw new IOException("Shizuku has stopped", e); }
        catch (RuntimeException e) { out.recycle(); throw new IOException("Shizuku: " + e.getMessage(), e); }
        finally { in.recycle(); }
    }
    @Override public Bundle call(String method, String arg, Bundle extras) {
        if (!"sendBinder".equals(method) || extras == null) return null;
        extras.setClassLoader(BinderContainer.class.getClassLoader());
        BinderContainer c = extras.getParcelable("moe.shizuku.privileged.api.intent.extra.BINDER");
        IBinder old = shizuku;
        if (old != null && old.pingBinder()) return new Bundle();  // it is given more than once, and may be told of us only once
        if (c != null && c.binder != null) try {
            final Bundle who = new Bundle();
            who.putInt("shizuku:attach-api-version", 13);
            who.putString("shizuku:attach-package-name", getContext().getPackageName());
            call(c.binder, SERVICE, 18, new Args() { @Override public void write(Parcel p) { p.writeStrongBinder(ME); p.writeInt(1); who.writeToParcel(p, 0); } }).recycle();
            shizuku = c.binder;
        } catch (IOException e) { Files.note(new File(getContext().getFilesDir(), "state/overlay.txt"), "Shizuku: " + e.getMessage()); }
        return new Bundle();
    }

    static int state(Context c) {
        IBinder b = shizuku;
        if (b != null && b.pingBinder()) try {
            Parcel p = call(b, SERVICE, 16, null);  // checkSelfPermission
            boolean yes = p.readInt() != 0;
            p.recycle();
            return yes ? READY : ASKS;
        } catch (IOException e) { return STOPPED; }
        try { c.getPackageManager().getPackageInfo(APP, 0); return STOPPED; } catch (PackageManager.NameNotFoundException e) { return ABSENT; }
    }
    static void ask(Answer a) throws IOException {
        IBinder b = shizuku;
        if (b == null) throw new IOException("Shizuku has stopped");
        answer = a;
        call(b, SERVICE, 15, new Args() { @Override public void write(Parcel p) { p.writeInt(1); } }).recycle();  // requestPermission
    }

    /** A command with the rights of Shizuku. */
    @Override public Files.Command run(final String... command) throws IOException {
        IBinder b = shizuku;
        if (b == null) throw new IOException("Shizuku has stopped");
        Parcel p = call(b, SERVICE, 8, new Args() { @Override public void write(Parcel in) { in.writeStringArray(command); in.writeStringArray(null); in.writeString(null); } });  // newProcess
        final IBinder it = p.readStrongBinder();
        p.recycle();
        if (it == null) throw new IOException("Shizuku could not run a command");
        final InputStream from = new ParcelFileDescriptor.AutoCloseInputStream(pipe(it, 2)), wrong = new ParcelFileDescriptor.AutoCloseInputStream(pipe(it, 3));
        return new Files.Command() {
            @Override public InputStream from() { return from; }
            @Override public InputStream wrong() { return wrong; }
            @Override public void close() {
                try { call(it, PROCESS, 6, null).recycle(); } catch (IOException e) { /* it has ended */ }
                for (Closeable c : new Closeable[] { from, wrong }) try { c.close(); } catch (IOException e) { /* nothing left to do */ }
            }
        };
    }
    private static ParcelFileDescriptor pipe(IBinder process, int code) throws IOException {
        Parcel p = call(process, PROCESS, code, null);
        try {
            ParcelFileDescriptor f = p.readInt() != 0 ? ParcelFileDescriptor.CREATOR.createFromParcel(p) : null;
            if (f == null) throw new IOException("Shizuku gave no pipe");
            return f;
        } finally { p.recycle(); }
    }

    @Override public boolean onCreate() { return true; }
    @Override public Cursor query(Uri u, String[] a, String b, String[] c, String d) { return null; }
    @Override public String getType(Uri u) { return null; }
    @Override public Uri insert(Uri u, ContentValues v) { return null; }
    @Override public int delete(Uri u, String a, String[] b) { return 0; }
    @Override public int update(Uri u, ContentValues v, String a, String[] b) { return 0; }
}

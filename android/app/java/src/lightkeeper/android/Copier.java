package lightkeeper.android;

import android.app.*;
import android.content.*;
import android.net.Uri;
import android.os.*;
import java.io.*;
import java.util.*;

/**
 * Writes the parts of a backup to the places that the player has chosen for them, or reads them back. It goes on while the player does something else or the
 * screen is off, shows a notification with a bar meanwhile, and another one at the end.
 */
public final class Copier extends Service {
    static final int BACKUP = 1, RESTORE = 2;
    private static final int RUNS = 1, ENDED = 2;
    private static final String CHANNEL = "backup", STOP = "stop";
    // For the first page, which is in the same process
    static volatile int kind;  // 0: nothing runs
    static volatile String what = "", ended;  // ended: what it has to say at the end, until the page has shown it
    static volatile int thousandth;
    private static volatile boolean stop;

    /** parts: the number of each one, when they are written. */
    static void start(Context c, int kind, ArrayList<Uri> places, int[] parts) {
        Intent i = new Intent(c, Copier.class).putExtra("kind", kind).putExtra("parts", parts).addFlags(kind == BACKUP ? Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION : Intent.FLAG_GRANT_READ_URI_PERMISSION);
        ClipData d = ClipData.newRawUri("parts", places.get(0));  // the right to use them goes with it, also when the page is closed
        for (Uri u : places.subList(1, places.size())) d.addItem(new ClipData.Item(u));
        i.setClipData(d);
        for (Uri u : places) try { c.getContentResolver().takePersistableUriPermission(u, i.getFlags() & 3); } catch (RuntimeException e) { /* not every app gives it for longer: then the service has it while it runs */ }
        Copier.kind = kind;
        what = "One moment";
        thousandth = 0;
        ended = null;
        stop = false;
        try { Context.class.getMethod("startForegroundService", Intent.class).invoke(c, i); }
        catch (ReflectiveOperationException e) { Copier.kind = 0; ended = "It could not be started: " + (e.getCause() != null ? e.getCause() : e); }
    }
    static void stop() { stop = true; }
    /** Which parts of this backup have been written. */
    static Set<String> done(Context c, String id) {
        SharedPreferences s = c.getSharedPreferences("backup", MODE_PRIVATE);
        return id.equals(s.getString("id", "")) ? new HashSet<>(s.getStringSet("done", new HashSet<String>())) : new HashSet<String>();
    }

    /** What was written is forgotten: the next backup writes all parts. */
    static void forget(Context c) { c.getSharedPreferences("backup", MODE_PRIVATE).edit().clear().commit(); }
    /** Asks the place of each part if it is still there, and forgets those that the player has deleted. It can take a moment. If the app there does not tell us, the part counts as written. */
    static void check(Context c, String id) {
        SharedPreferences s = c.getSharedPreferences("backup", MODE_PRIVATE);
        Set<String> done = done(c, id), left = new HashSet<>(done);
        for (String n : done) {
            String at = s.getString("part" + n, null);
            if (at == null) continue;
            try (android.database.Cursor q = c.getContentResolver().query(Uri.parse(at), new String[] { "document_id" }, null, null, null)) { if (q != null && q.getCount() == 0) left.remove(n); }
            catch (SecurityException e) { /* we may not ask any more */ }
            catch (RuntimeException e) { if (e.getCause() instanceof FileNotFoundException || String.valueOf(e.getMessage()).contains("FileNotFound")) left.remove(n); }
        }
        if (left.size() < done.size()) s.edit().putStringSet("done", left).commit();
    }

    private NotificationManager manager() { return (NotificationManager) getSystemService(NOTIFICATION_SERVICE); }
    private Notification.Builder builder(int icon, String title, String text) {
        Notification.Builder b;
        try {
            Class<?> channel = Class.forName("android.app.NotificationChannel");
            Object it = channel.getConstructor(String.class, CharSequence.class, int.class).newInstance(CHANNEL, "Backup", 2 /* low: without a sound */);
            NotificationManager.class.getMethod("createNotificationChannel", channel).invoke(manager(), it);
            it = channel.getConstructor(String.class, CharSequence.class, int.class).newInstance(CHANNEL + "_end", "Backup finished", 3);
            NotificationManager.class.getMethod("createNotificationChannel", channel).invoke(manager(), it);
            b = Notification.Builder.class.getConstructor(Context.class, String.class).newInstance(this, icon == android.R.drawable.stat_sys_upload || icon == android.R.drawable.stat_sys_download ? CHANNEL : CHANNEL + "_end");
        } catch (ReflectiveOperationException e) { b = new Notification.Builder(this); }
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, Start.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK), 0x04000000 /* FLAG_IMMUTABLE */);
        return b.setSmallIcon(icon).setContentTitle(title).setContentText(text).setContentIntent(open).setStyle(new Notification.BigTextStyle().bigText(text)).setColor(0xFFE9C46A);
    }
    private Notification running(int kind) {
        PendingIntent end = PendingIntent.getService(this, 1, new Intent(this, Copier.class).setAction(STOP), 0x04000000);
        return builder(kind == BACKUP ? android.R.drawable.stat_sys_upload : android.R.drawable.stat_sys_download, kind == BACKUP ? "Backing up the game" : "Restoring the game", what + ", " + thousandth / 10 + " %")
            .setProgress(1000, thousandth, thousandth == 0).setOngoing(true).setOnlyAlertOnce(true).addAction(new Notification.Action.Builder(null, "Stop", end).build()).build();
    }

    @Override public IBinder onBind(Intent i) { return null; }
    @Override public int onStartCommand(final Intent i, int flags, int id) {
        if (i == null || STOP.equals(i.getAction())) { stop = true; if (kind == 0) stopSelf(); return START_NOT_STICKY; }
        final int kind = i.getIntExtra("kind", BACKUP);
        startForeground(RUNS, running(kind));
        final PowerManager.WakeLock awake = ((PowerManager) getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "lightkeeper:backup");
        awake.acquire(12 * 3600 * 1000L);
        new Thread("backup") { @Override public void run() {
            String title, text;
            boolean well = false;
            try {
                text = kind == BACKUP ? backup(i) : restore(i);
                title = kind == BACKUP ? "The backup is written" : "The backup is restored";
                well = true;
            } catch (Stopped e) { title = "Stopped"; text = kind == BACKUP ? "The backup is not complete. Press \"Back up to Google Drive\" to go on with the parts that are missing." : "Not everything is restored yet. Press \"Restore a backup\" to go on."; }
            catch (Files.Problem | IOException | RuntimeException e) {
                title = kind == BACKUP ? "The backup is not complete" : "Not everything is restored yet";
                text = (e.getMessage() == null ? e.toString() : e.getMessage()) + (kind == BACKUP ? "\nPress \"Back up to Google Drive\" to go on with the parts that are missing." : "");
                Files.note(new File(getFilesDir(), "state/overlay.txt"), title + ": " + e);
            }
            stopForeground(true);
            manager().notify(ENDED, builder(well ? kind == BACKUP ? android.R.drawable.stat_sys_upload_done : android.R.drawable.stat_sys_download_done : android.R.drawable.stat_notify_error, title, text).setAutoCancel(true).build());
            ended = title + ". " + text;
            Copier.kind = 0;
            if (awake.isHeld()) awake.release();
            stopSelf();
        } }.start();
        return START_NOT_STICKY;
    }

    private static final class Stopped extends IOException { }
    /** The bar for all parts together. */
    private Files.Progress progress(final int kind, final long before, final long all) {
        final long[] last = { 0 };
        return new Files.Progress() { @Override public void at(String now, long done, long size) {
            if (stop) throw new Halt();
            what = now;
            thousandth = (int) Math.min(1000, (before + done) * 1000 / Math.max(1, all));
            if (SystemClock.uptimeMillis() - last[0] < 1000) return;
            last[0] = SystemClock.uptimeMillis();
            manager().notify(RUNS, running(kind));
        } };
    }
    private static final class Halt extends RuntimeException { }

    private String backup(Intent i) throws IOException, Files.Problem {
        Backup b = new Files(this).backup();
        if (b == null) throw new Files.Problem("The game has changed. Start the backup again.");
        int[] parts = i.getIntArrayExtra("parts");
        ClipData c = i.getClipData();
        long all = 0, before = 0;
        for (int n : parts) all += b.length(n);
        for (int k = 0; k < parts.length; k++) {
            int n = parts[k];
            Uri to = c.getItemAt(k).getUri();
            try (OutputStream o = getContentResolver().openOutputStream(to, "w")) {
                if (o == null) throw new IOException("part " + n + " cannot be written there");
                b.write(n, o, progress(BACKUP, before, all), "Part " + n + " of " + b.parts());
            } catch (Halt e) { drop(to); throw new Stopped(); }
            catch (IOException | RuntimeException e) { drop(to); throw new IOException("Part " + n + ": " + e.getMessage(), e); }
            before += b.length(n);
            Set<String> done = done(this, b.id);
            done.add("" + n);
            getSharedPreferences("backup", MODE_PRIVATE).edit().putString("id", b.id).putStringSet("done", done).putString("part" + n, to.toString()).commit();
        }
        int left = b.parts() - done(this, b.id).size();
        return left > 0 ? "Still to come: " + left + (left == 1 ? " part." : " parts.") + " Wait until Google Drive has uploaded these, then press \"Back up to Google Drive\" again."
            : "Google Drive has all " + b.parts() + " parts now and uploads them by itself. Before you delete anything, look in Drive if they are all there.";
    }
    /** Half a part is of no use to anybody. */
    private void drop(Uri u) { try { android.provider.DocumentsContract.deleteDocument(getContentResolver(), u); } catch (Exception e) { /* then it stays */ } }

    private String restore(Intent i) throws IOException, Files.Problem {
        ClipData c = i.getClipData();
        int n = c.getItemCount();
        boolean all = false;
        Files f = new Files(this);
        for (int k = 0; k < n; k++) try (InputStream in = getContentResolver().openInputStream(c.getItemAt(k).getUri())) {
            if (in == null) throw new IOException("a part cannot be read");
            final Files.Progress p = progress(RESTORE, 0, 1000);
            final int now = k, of = n;
            all = f.restore(in, k == 0, new Files.Progress() { @Override public void at(String what, long done, long size) { p.at(what, (now * 1000 + (size > 0 ? done * 1000 / size : 0)) / of, 1000); } });
        } catch (Halt e) { throw new Stopped(); }
        return all ? "Everything is there. Open Lightkeeper to go on." : "Some parts are still missing. Lightkeeper says which ones.";
    }
}

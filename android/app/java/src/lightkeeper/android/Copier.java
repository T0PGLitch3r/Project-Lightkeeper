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
    static final int BACKUP = 1, RESTORE = 2, LEND = 3;  // LEND: another app reads the parts by itself (Backups.java), and this only keeps us running and shows how far it is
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
        if (!places.isEmpty()) {
            ClipData d = ClipData.newRawUri("parts", places.get(0));  // the right to use them goes with it, also when the page is closed
            for (Uri u : places.subList(1, places.size())) d.addItem(new ClipData.Item(u));
            i.setClipData(d);
        }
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
        SharedPreferences s = Cloud.saved(c);
        Set<String> old = id.equals(s.getString("id", "")) ? s.getStringSet("done", null) : null;  // from before there were several places
        return new HashSet<>(s.getStringSet("done " + id, old != null ? old : new HashSet<String>()));
    }

    static void wrote(Context c, String id, int part, Uri place) {
        synchronized (Copier.class) {
            Set<String> done = done(c, id);
            done.add("" + part);
            SharedPreferences.Editor e = Cloud.saved(c).edit().putStringSet("done " + id, done);
            if (place != null) e.putString("latest", id);
            if (place != null) e.putString("part" + part + " " + id, place.toString()); else e.remove("part" + part + " " + id);
            e.commit();
        }
    }
    /** The parts that were chosen for a restore which is not finished, or else those of the last backup from here, as far as we may still read them: nobody has to look for them again. */
    static ArrayList<Uri> known(Context c) {
        SharedPreferences s = Cloud.saved(c);
        List<String> l = new ArrayList<>();
        for (String u : s.getString("restore", "").split("\n")) if (!u.isEmpty()) l.add(u);
        if (l.isEmpty()) {
            String id = s.getString("latest", s.getString("id", ""));
            TreeSet<Integer> numbers = new TreeSet<>();
            for (String n : done(c, id)) numbers.add(Integer.parseInt(n));
            for (int n : numbers) { String u = s.getString("part" + n + " " + id, id.equals(s.getString("id", "")) ? s.getString("part" + n, null) : null); if (u != null) l.add(u); }
        }
        Set<String> may = new HashSet<>();
        for (UriPermission p : c.getContentResolver().getPersistedUriPermissions()) if (p.isReadPermission()) may.add(p.getUri().toString());
        ArrayList<Uri> found = new ArrayList<>();
        for (String u : l) { if (!may.contains(u)) return new ArrayList<>(); found.add(Uri.parse(u)); }
        return found;
    }
    /** What was written is forgotten: the next backup writes all parts. */
    static void forget(Context c, String id) { Cloud.saved(c).edit().putStringSet("done " + id, new HashSet<String>()).commit(); }
    /** Asks the place of each part if it is still there, and forgets those that the player has deleted. It can take a moment. If the app there does not tell us, the part counts as written. */
    static void check(Context c, String id) {
        SharedPreferences s = Cloud.saved(c);
        Set<String> done = done(c, id), left = new HashSet<>(done);
        for (String n : done) {
            String at = s.getString("part" + n + " " + id, id.equals(s.getString("id", "")) ? s.getString("part" + n, null) : null);
            if (at == null) continue;
            try (android.database.Cursor q = c.getContentResolver().query(Uri.parse(at), new String[] { "document_id" }, null, null, null)) { if (q != null && q.getCount() == 0) left.remove(n); }
            catch (SecurityException e) { /* we may not ask any more */ }
            catch (RuntimeException e) { if (e.getCause() instanceof FileNotFoundException || String.valueOf(e.getMessage()).contains("FileNotFound")) left.remove(n); }
        }
        if (left.size() < done.size()) s.edit().putStringSet("done " + id, left).commit();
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
        return builder(kind != RESTORE ? android.R.drawable.stat_sys_upload : android.R.drawable.stat_sys_download, kind != RESTORE ? "Backing up the game" : "Restoring the game", what + ", " + thousandth / 10 + " %")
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
                text = kind == LEND ? lend(i) : kind == BACKUP ? backup(i) : restore(i);
                title = kind == LEND ? "The backup is handed over" : kind == BACKUP ? "The backup is written" : "The backup is restored";
                well = true;
            } catch (Stopped e) { title = "Stopped"; text = kind != RESTORE ? "The backup is not complete. Press the backup button to go on with the parts that are missing." : "Not everything is restored yet. Press \"Restore a backup\" to go on."; }
            catch (Files.Problem | IOException | RuntimeException e) {
                title = kind != RESTORE ? "The backup is not complete" : "Not everything is restored yet";
                text = (e.getMessage() == null ? e.toString() : e.getMessage()) + (kind != RESTORE ? "\nPress the backup button to go on with the parts that are missing." : "");
                Files.note(new File(getFilesDir(), "state/overlay.txt"), title + ": " + e);
            }
            stopForeground(true);
            manager().notify(ENDED, builder(well ? kind != RESTORE ? android.R.drawable.stat_sys_upload_done : android.R.drawable.stat_sys_download_done : android.R.drawable.stat_notify_error, title, text).setAutoCancel(true).build());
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
        Cloud cloud = Cloud.now(this);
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
            wrote(this, cloud.key(b), n, cloud.asks() ? to : null);
            if (!cloud.id.equals("mega")) Cloud.saved(this).edit().putString("place " + cloud.id, to.toString()).commit();
        }
        int left = b.parts() - done(this, cloud.key(b)).size();
        boolean here = cloud.id.equals("phone");
        return left > 0 ? "Still to come: " + left + (left == 1 ? " part." : " parts.") + (here ? "" : " Wait until " + cloud.called() + " has uploaded these.") + " Then press the backup button again."
            : here ? "All " + b.parts() + " parts are where you wanted them. Best copy them to another device, too."
            : "All " + b.parts() + " parts are with " + cloud.called() + " now, which uploads them by itself. Before you delete anything, look there if they are all complete." + (cloud.id.equals("mega") ? " Leave MEGA open until then." : "");
    }
    /** Until the other app has read all of them and closed them; some read everything twice, first to check it. */
    private String lend(Intent i) throws IOException, Files.Problem {
        Backup b = new Files(this).backup();
        if (b == null) throw new Files.Problem("The game has changed. Start the backup again.");
        int[] parts = i.getIntArrayExtra("parts");
        Cloud cloud = Cloud.now(this);
        long all = 0;
        for (int n : parts) all += b.length(n);
        Files.Progress p = progress(LEND, 0, all);
        for (;;) {
            long read = 0, quiet = SystemClock.elapsedRealtime() - Backups.last;
            int whole = 0;
            for (int n : parts) { Long k = Backups.far.get(n); if (k == null) continue; read += Math.min(k, b.length(n)); if (k >= b.length(n)) whole++; }
            try { p.at(whole + " of " + parts.length + " read by " + cloud.called(), read, all); } catch (Halt e) { Backups.stop = true; throw new Stopped(); }
            if (whole == parts.length && Backups.open.get() <= 0 && quiet > 120000) break;
            if (quiet > 900000) {
                if (whole == parts.length) break;
                throw new Files.Problem(cloud.called() + " has read " + whole + " of " + parts.length + " parts, and nothing for a quarter of an hour. Look there what it says.");
            }
            SystemClock.sleep(500);
        }
        int left = b.parts() - done(this, cloud.key(b)).size();
        return (left > 0 ? "Still to come: " + left + (left == 1 ? " part. " : " parts. ") + "Press the backup button again for the rest. " : "") + "Before you delete anything, look in " + (cloud.app == null ? "the other app" : cloud.name) + " if all parts are there.";
    }
    /** Half a part is of no use to anybody. */
    private void drop(Uri u) { try { android.provider.DocumentsContract.deleteDocument(getContentResolver(), u); } catch (Exception e) { /* then it stays */ } }

    private String restore(Intent i) throws IOException, Files.Problem {
        ClipData c = i.getClipData();
        Files f = new Files(this);
        List<Uri> todo = new ArrayList<>();
        List<Long> sizes = new ArrayList<>();
        long need = 0;
        for (int k = 0; k < c.getItemCount(); k++) {
            Uri u = c.getItemAt(k).getUri();
            String name = "";
            long size = 0;
            try (android.database.Cursor q = getContentResolver().query(u, new String[] { "_display_name", "_size" }, null, null, null)) { if (q != null && q.moveToFirst()) { name = "" + q.getString(0); size = q.getLong(1); } } catch (RuntimeException e) { /* it works without, too */ }
            if (f.restored(name)) continue;  // it is here already, and is not downloaded again
            todo.add(u);
            sizes.add(size);
            need += size;
        }
        int n = todo.size();
        if (n == 0) return "These parts are here already. Lightkeeper says which ones are missing.";
        long free = new StatFs(f.base.exists() ? f.base.getPath() : getFilesDir().getPath()).getAvailableBytes();
        if (free < need) throw new Files.Problem("The phone needs " + gb(need - free) + " GB more free space for these parts.");
        boolean all = false;
        try {
            for (int k = 0; k < n; k++) {
                final int now = k, of = n;
                final Files.Progress p = progress(RESTORE, 0, 1000);
                final int[] from = { 0 };
                try (InputStream in = open(todo.get(k), sizes.get(k), k, n, p, from)) {
                    all = f.restore(in, k == 0, new Files.Progress() { @Override public void at(String what, long done, long size) { p.at(what, (now * 1000 + from[0] + (size > 0 ? done * (1000 - from[0]) / size : 0)) / of, 1000); } });
                }
            }
        } catch (Halt e) { throw new Stopped(); }
        if (all) Cloud.saved(this).edit().remove("restore").commit();
        return all ? "Everything is there. Open Lightkeeper to go on." : "Some parts are still missing. Lightkeeper says which ones.";
    }
    private static String gb(long n) { return String.format(Locale.US, "%.1f", n / 1e9); }
    /**
     * An app like Google Drive first downloads the whole part, and says nothing until that is done. How far it is can only be guessed, from all that the phone
     * receives meanwhile. from: how much of the bar of this part that was, in thousandths.
     */
    private InputStream open(final Uri u, long size, int k, int n, Files.Progress p, int[] from) throws IOException {
        for (int again = 0; ; again++) {
            final CancellationSignal end = new CancellationSignal();
            final Object[] got = new Object[1];  // the stream, or what went wrong
            final boolean[] over = { false };
            new Thread("open") { @Override public void run() {
                Object o;
                try { android.content.res.AssetFileDescriptor f = getContentResolver().openAssetFileDescriptor(u, "r", end); o = f == null ? new IOException("a part cannot be read") : f.createInputStream(); }
                catch (IOException | RuntimeException e) { o = e; }
                synchronized (got) {
                    if (!over[0]) got[0] = o; else if (o instanceof InputStream) try { ((InputStream) o).close(); } catch (IOException e) { /* nobody wants it any more */ }
                    got.notifyAll();
                }
            } }.start();
            long begun = SystemClock.elapsedRealtime(), first = android.net.TrafficStats.getTotalRxBytes(), last = first, news = begun;
            for (;;) {
                Object o;
                synchronized (got) {
                    if (got[0] == null) try { got.wait(500); } catch (InterruptedException e) { /* never */ }
                    o = got[0];
                }
                if (o instanceof InputStream) return (InputStream) o;
                long now = SystemClock.elapsedRealtime(), here = android.net.TrafficStats.getTotalRxBytes();
                if (o != null) {
                    if (again < 2 && !stop) { SystemClock.sleep(3000); break; }
                    Exception e = (Exception) o;
                    throw new IOException("Part " + (k + 1) + " of " + n + " could not be downloaded: " + (e.getMessage() == null ? e.toString() : e.getMessage()), e);
                }
                if (here > last + (100 << 10)) { last = here; news = now; }
                if (now - begun > 2000) {
                    long done = Math.max(0, here - first);
                    if (size > 0) { done = Math.min(done, size); from[0] = (int) (done * 700 / size); }
                    String what = "Downloading part " + (k + 1) + " of " + n + (size > 0 ? ", about " + gb(done) + " of " + gb(size) + " GB" : "") + (now - news > 60000 ? " (nothing arrives at the moment: check the connection)" : "");
                    try { p.at(what, (k * 1000 + from[0]) / n, 1000); }
                    catch (Halt e) { synchronized (got) { over[0] = true; if (got[0] instanceof InputStream) ((InputStream) got[0]).close(); } end.cancel(); throw e; }
                }
            }
        }
    }
}

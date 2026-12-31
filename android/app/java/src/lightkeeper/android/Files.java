package lightkeeper.android;

import android.content.Context;
import android.os.Environment;
import android.os.StatFs;
import java.io.*;
import java.util.*;
import java.util.zip.*;

/** Gets the player's own files ready: what they have copied into the folder Lightkeeper on the phone, and what comes with the app. */
final class Files {
    interface Progress { void at(String what, long done, long all); }
    static class Problem extends Exception { Problem(String s) { super(s); } }
    /** Something that the player has to add first: the game's folder, or its app. */
    static final class Missing extends Problem { final boolean app; Missing(boolean app, String s) { super(s); this.app = app; } }
    /** Something that can run a command where this app itself may not look (Helper.java). */
    interface Source { Command run(String... command) throws IOException; }
    interface Command extends Closeable { InputStream from(); InputStream wrong(); }
    static final String GAME = "com.netease.g108na";
    static final String[] LIBS = { "libGame.so", "libNgSocialNet.so" };

    final Context context;
    final File home, state, srv;  // the app's own folder; ours for the game; ours for the server
    File base, game;  // the folder on the phone; the game's files folder
    Files(Context c) {
        context = c;
        home = c.getFilesDir();
        state = new File(home, "state");
        srv = new File(home, "srv");
        place();
    }
    /** The folder Lightkeeper next to Download. If there is nothing in it: the app's own folder in Android/obb. */
    private void place() {
        base = new File(Environment.getExternalStorageDirectory(), "Lightkeeper");
        File obb = context.getObbDir();
        if (obb != null && !new File(base, "data.zip").exists() && find(base) == null && (new File(obb, "data.zip").exists() || find(obb) != null)) base = obb;
        game = new File(base, "files");
    }

    // ---- the game's own folder, as the game has made it on this phone ----
    private static final String PATCH = "LocalData/Patch";
    static File[] packs(File files) {
        File[] l = new File(files, PATCH).listFiles(new FileFilter() { @Override public boolean accept(File f) { return f.getName().endsWith(".mpk"); } });
        if (l != null) Arrays.sort(l);
        return l == null ? new File[0] : l;
    }
    /** The folder files of the game, somewhere below this one (com.netease.g108na/files, Android/data/..., or itself), or null. */
    static File find(File below) {
        ArrayDeque<File> todo = new ArrayDeque<>();
        todo.add(below);
        int start = below.getPath().split("/").length;
        for (int seen = 0; !todo.isEmpty() && seen < 4000; seen++) {
            File d = todo.poll();
            if (packs(d).length > 0) return d;
            File[] in = d.getPath().split("/").length - start < 6 ? d.listFiles() : null;
            if (in != null) for (File f : in) if (f.isDirectory() && !f.getName().startsWith(".")) todo.add(f);
        }
        return null;
    }
    /** Where such a pack ends, as the game's index next to it says: a copy that was interrupted is shorter. -1: that cannot be read. */
    static long end(File pack) {
        try (RandomAccessFile f = new RandomAccessFile(new File(pack.getPath() + "info"), "r")) {
            if (f.length() > 64 << 20) return -1;
            byte[] b = new byte[(int) f.length()];
            f.readFully(b);
            java.nio.ByteBuffer n = java.nio.ByteBuffer.wrap(b).order(java.nio.ByteOrder.LITTLE_ENDIAN);
            long most = 0;
            for (int at = 0; at < b.length; ) {  // length of the name, name, 8 bytes, size, 36 bytes with the checksum, place
                at += 4 + n.getInt(at);
                most = Math.max(most, n.getLong(at + 8) + n.getLong(at + 52));
                at += 60;
            }
            return most;
        } catch (IOException | RuntimeException e) { return -1; }
    }
    /** Whose files these are: a newer version of the game has packs of another size. */
    private String version() {
        StringBuilder s = new StringBuilder("1");  // counts up when take.py makes something else
        for (File f : packs(game)) s.append(' ').append(f.getName()).append(' ').append(f.length());
        return s.toString();
    }
    private boolean fromPc() { return new File(base, "data.zip").exists(); }
    /** The server's files have to be made on this phone first (app/server/take.py). */
    boolean untaken() {
        return !fromPc() && !(read(new File(srv, "runtime/taken.txt"), 4000).trim().equals(version()) && new File(srv, "runtime/tables/SpaceData.json").exists());
    }
    /** The next start of the game makes them, or plays as always. */
    void take(boolean on) throws IOException {
        File here = new File(state, "take"), there = new File(srv, "runtime/take");
        new File(srv, "runtime/taking.txt").delete();
        if (!on) { here.delete(); there.delete(); return; }
        for (File f : new File[] { there, here }) { f.getParentFile().mkdirs(); try (FileWriter w = new FileWriter(f)) { w.write(version()); } }
    }
    boolean taking() { return new File(state, "take").exists(); }
    String taken() { return read(new File(srv, "runtime/taking.txt"), 1000).trim(); }

    /** The game's app: every .apk in the folder, and the app itself if it is installed. It can be in several parts. */
    private List<File> apps() {
        List<File> l = new ArrayList<>();
        File[] in = base.listFiles();
        if (in != null) { Arrays.sort(in); for (File f : in) if (f.getName().endsWith(".apk") && f.isFile()) l.add(f); }
        try {
            android.content.pm.ApplicationInfo i = context.getPackageManager().getApplicationInfo(GAME, 0);
            l.add(new File(i.sourceDir));
            if (i.splitSourceDirs != null) for (String s : i.splitSourceDirs) l.add(new File(s));
        } catch (android.content.pm.PackageManager.NameNotFoundException e) { /* not installed */ }
        return l;
    }
    /** What the game needs of its app: {name in it, file}. */
    private List<String[]> parts() {
        List<String[]> l = new ArrayList<>();
        for (String s : LIBS) l.add(new String[] { "lib/" + arch() + "/" + s, new File(home, "lib/" + s).getPath() });
        for (String s : new String[] { "Engine.mpk", "Engine.mpkinfo", "Resources.mpk", "Resources.mpkinfo" }) l.add(new String[] { "assets/" + s, new File(state, "assets/" + s).getPath() });
        return l;
    }
    private void unpack(Progress p) throws IOException, Problem {
        List<File> apps = apps();
        StringBuilder which = new StringBuilder();
        for (File f : apps) which.append(f.getName()).append(' ').append(f.length()).append(' ');
        File mark = new File(home, "game.txt");
        boolean there = true;
        for (String[] q : parts()) there &= new File(q[1]).exists();
        if (there && (apps.isEmpty() || which.toString().trim().equals(read(mark, 4000).trim()))) return;  // it is unpacked, and may be gone since then
        List<ZipFile> open = new ArrayList<>();
        try {
            for (File f : apps) try { open.add(new ZipFile(f)); } catch (IOException e) { if (f.getParentFile().equals(base)) throw new Problem(f.getName() + " is not complete. Add the game's APK again."); }
            Map<String[], ZipFile> from = new LinkedHashMap<>();
            long all = 0;
            for (String[] q : parts()) {
                for (ZipFile z : open) if (z.getEntry(q[0]) != null) { from.put(q, z); all += z.getEntry(q[0]).getSize(); break; }
                if (from.containsKey(q)) continue;
                boolean other = false;
                for (ZipFile z : open) other |= z.getEntry("lib/x86_64/libGame.so") != null || z.getEntry("lib/arm64-v8a/libGame.so") != null;
                if (q[0].startsWith("lib/") && other) throw new Missing(true, "This APK of the game is for another kind of phone. It needs the one with the part " + arch() + ".");
                if (q[0].startsWith("lib/")) throw new Missing(true, "Now the game's app: choose its APK file. If the game is installed on this phone, that is not needed.");
                throw new Missing(true, "A part of the game's app is missing (" + q[0] + "). If your APK came in several files, add the others too.");
            }
            room(all);
            mark.delete();
            long[] done = { 0 };
            for (Map.Entry<String[], ZipFile> e : from.entrySet()) {
                ZipEntry x = e.getValue().getEntry(e.getKey()[0]);
                try (InputStream in = e.getValue().getInputStream(x)) { copy(in, new File(e.getKey()[1]), x.getSize(), "Unpacking the game's app", done, all, p); }
            }
            try (FileWriter w = new FileWriter(mark)) { w.write(which.toString().trim()); }
        } finally { for (ZipFile z : open) z.close(); }
    }
    private void room(long need) throws Problem {
        long free = new StatFs(home.getPath()).getAvailableBytes(), all = need + (300L << 20);
        if (free < all) throw new Problem("The phone needs " + mb(all - free) + " more free space.");
    }
    /** The game writes its index anew when it misses something, and is then out of date for itself. So it gets the first one back, as with data.zip. */
    private void index(Progress p) throws IOException, Problem {
        File kept = new File(home, "index"), mark = new File(home, "index.txt"), patch = new File(game, PATCH);
        String now = version();
        boolean fresh = !now.equals(read(mark, 4000).trim());
        File[] l = (fresh ? patch : kept).listFiles();
        List<File> todo = new ArrayList<>();
        long all = 0;
        if (l != null) for (File f : l) {
            String n = f.getName();
            if (f.isFile() && (n.endsWith(".mpkinfo") || n.contains("patchlist") || n.contains("patchmd5")) && (fresh || new File(patch, n).length() != f.length())) { todo.add(f); all += f.length(); }
        }
        if (fresh) { mark.delete(); delete(kept); room(all); }
        long[] done = { 0 };
        for (File f : todo) try (InputStream in = new FileInputStream(f)) { copy(in, new File(fresh ? kept : patch, f.getName()), f.length(), "Keeping the game's index", done, all, p); }
        if (fresh) try (FileWriter w = new FileWriter(mark)) { w.write(now); }
    }
    /** Without a PC: the game's folder and its app are all there is. */
    private void raw(Progress p) throws IOException, Problem {
        if (unfinished().exists()) throw new Missing(false, "Not all of the game's files are here yet. Do it once more: it goes on where it stopped.");
        File from = find(base);
        if (from == null) throw new Missing(false, "Lightkeeper needs the files of your own copy of Destiny: Rising. The game must have downloaded everything first.");
        if (!from.equals(game)) {
            if (game.exists() && !game.renameTo(new File(base, "files before " + System.currentTimeMillis() / 1000)) || !from.renameTo(game)) throw new Problem(from + " could not be moved to " + game);
        }
        if (version().equals(read(new File(home, "index.txt"), 4000).trim())) index(p);  // before the look at it: the game may have cut it
        List<String> short_ = new ArrayList<>();
        for (File f : packs(game)) {
            long end = end(f);
            if (end < 0) short_.add(f.getName() + "info");
            else if (f.length() < end) short_.add(f.getName() + " (" + mb(f.length()) + " of " + mb(end) + ")");
        }
        if (!short_.isEmpty()) throw new Missing(false, "The game's folder is not complete. Add it again. Still to come:\n" + android.text.TextUtils.join("\n", short_));
        String[] lists = new File(game, PATCH).list(new FilenameFilter() { @Override public boolean accept(File d, String n) { return n.startsWith("patchmd5_"); } });
        if (lists == null || lists.length == 0) throw new Missing(false, "The game's folder has no list of its files (patchmd5). Start the game once, let it download everything, and add its folder again.");
        unpack(p);
        index(p);
        own(p);
        try (FileWriter w = new FileWriter(new File(srv, "runtime/game.txt"))) { w.write(game.getPath()); }
    }

    // ---- straight out of Android/data ----
    private static final String LIST = "am force-stop " + GAME + " >/dev/null 2>&1; cd \"$1\" || exit 1; find . -type f -exec stat -c '%s %n' {} +; echo LKend";
    // Each file as "LK size" and its bytes. Everything goes in as arguments: what is written to a command of Shizuku can stay in its buffer
    private static final String GIVE = "cd \"$1\" || exit 1; shift; for f; do if [ -r \"$f\" ]; then printf 'LK%s\\n' \"$(stat -c %s \"$f\")\"; cat \"$f\"; else printf 'LK-1\\n'; fi; done",
        DROP = "cd \"$1\" || exit 1; rm -f \"$2\"; echo LKend";
    private static final long BIG = 100L << 20;
    private static String line(InputStream in) throws IOException {
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        for (int c; (c = in.read()) != '\n'; ) { if (c < 0) return b.size() > 0 ? b.toString("UTF-8") : null; b.write(c); }
        return b.toString("UTF-8");
    }
    /** So many bytes of a stream that goes on after them. */
    private static final class Piece extends FilterInputStream {
        private long left;
        Piece(InputStream in, long n) { super(in); left = n; }
        @Override public int read() throws IOException { byte[] b = new byte[1]; return read(b, 0, 1) < 1 ? -1 : b[0] & 255; }
        @Override public int read(byte[] b, int at, int n) throws IOException {
            if (left <= 0) return -1;
            int k = in.read(b, at, (int) Math.min(n, left));
            if (k > 0) left -= k;
            return k;
        }
        @Override public void close() { /* the next file comes out of the same stream */ }
    }
    /** Where the game keeps what it has downloaded. */
    static File original() { return new File(Environment.getExternalStorageDirectory(), "Android/data/" + GAME + "/files"); }
    /**
     * All of the game's files, with the help of somebody who may read them. What is there already is not read again, so it goes on after an interruption.
     * move: each big package is deleted there as soon as it is here, so that it never takes the space twice.
     */
    void fetch(Source by, boolean move, Progress p) throws IOException, Problem {
        String from = original().getPath();
        Map<String, Long> list = new LinkedHashMap<>();
        boolean whole = false;
        try (Command c = by.run("sh", "-c", LIST, "sh", from)) {
            InputStream in = new BufferedInputStream(c.from(), 1 << 16);
            for (String s; (s = line(in)) != null; ) {
                if (s.equals("LKend")) { whole = true; break; }
                int i = s.indexOf(" ./");
                if (i > 0 && !s.contains("/LocalData/Log/") && !s.contains("..")) list.put(s.substring(i + 3), Long.parseLong(s.substring(0, i)));
            }
            String wrong = whole ? null : line(c.wrong());
            if (wrong != null && wrong.contains("ermission")) throw new Problem("This phone does not let Shizuku read the game's folder either. Move the folder to Download yourself, and choose it here.");
            if (!whole) throw new Problem("There are no files of the game in Android/data. Is Destiny: Rising installed, and has it downloaded everything?");
        }
        boolean unfinished = unfinished().exists(), packs = false;
        for (String n : list.keySet()) packs |= n.startsWith(PATCH + "/") && n.endsWith(".mpk");
        if (!packs && !(unfinished && packs(game).length > 0)) throw new Problem("The game has not downloaded its files yet. Start it once, let it download everything, and try again.");
        long all = 0, most = 0;
        List<String> todo = new ArrayList<>(), gone = new ArrayList<>();
        for (Map.Entry<String, Long> e : list.entrySet()) {
            File to = new File(game, e.getKey());
            boolean here = to.exists() && to.length() == e.getValue();
            if (!here) { todo.add(e.getKey()); all += e.getValue(); most = Math.max(most, e.getValue()); }
            else if (unfinished && move && e.getValue() >= BIG) gone.add(e.getKey());
        }
        room(move ? Math.min(all, most + (200L << 20)) : all);
        base.mkdirs();
        try (FileWriter w = new FileWriter(unfinished())) { w.write("1"); }
        long[] done = { 0 };
        for (String n : gone) drop(by, from, n);
        for (int at = 0; at < todo.size(); ) {  // the big ones one by one, the many small ones together
            List<String> now = new ArrayList<>(Arrays.asList("sh", "-c", GIVE, "sh", from));
            int first = at;
            do now.add(todo.get(at++)); while (at < todo.size() && at - first < 200 && list.get(todo.get(at)) < BIG && list.get(todo.get(at - 1)) < BIG);
            try (Command c = by.run(now.toArray(new String[0]))) {
                InputStream in = new BufferedInputStream(c.from(), 1 << 18);
                for (String n : todo.subList(first, at)) {
                    String said = line(in);
                    if (said == null || !said.startsWith("LK")) throw new IOException("Shizuku has stopped. Start it again; it goes on where it was");
                    long size = Long.parseLong(said.substring(2).trim());
                    if (size != list.get(n)) throw new Problem(size < 0 ? n + " could not be read. Try it again." : "The game is changing its files. Close it, and try again.");
                    copy(new Piece(in, size), new File(game, n), size, "Getting the game's files", done, all, p);
                }
            }
            String n = todo.get(first);
            if (!move || list.get(n) < BIG) continue;
            try (RandomAccessFile f = new RandomAccessFile(new File(game, n), "rw")) { f.getFD().sync(); }  // really there, before the other one goes
            drop(by, from, n);
        }
        new File(home, "index.txt").delete();
        if (!unfinished().delete()) throw new IOException(unfinished() + " cannot be deleted");
    }
    private static void drop(Source by, String from, String name) throws IOException {
        try (Command c = by.run("sh", "-c", DROP, "sh", from, name)) { line(c.from()); }
    }
    private File unfinished() { return new File(base, "unfinished"); }

    /** The game's folder from another place on the phone. Moving takes no space and no time; copying goes on where it was interrupted. */
    void add(File from, boolean move, Progress p) throws IOException, Problem {
        base.mkdirs();
        if (move) {
            if (game.exists() && !game.renameTo(new File(base, "files before " + System.currentTimeMillis() / 1000))) throw new Problem(game + " cannot be replaced.");
            if (!from.renameTo(game)) throw new Problem("The folder could not be moved. Choose Copy instead.");
        } else {
            List<File> l = new ArrayList<>();
            tree(from, l);
            long all = 0;
            for (Iterator<File> it = l.iterator(); it.hasNext(); ) { File f = it.next(), to = new File(game, f.getPath().substring(from.getPath().length() + 1)); if (to.exists() && to.length() == f.length()) it.remove(); else all += f.length(); }
            room(all);
            try (FileWriter w = new FileWriter(unfinished())) { w.write("1"); }
            long[] done = { 0 };
            for (File f : l) try (InputStream in = new FileInputStream(f)) { copy(in, new File(game, f.getPath().substring(from.getPath().length() + 1)), f.length(), "Copying the game's files", done, all, p); }
        }
        new File(home, "index.txt").delete();
        unfinished().delete();
    }
    private static void tree(File d, List<File> to) {
        File[] in = d.listFiles();
        if (in != null) for (File f : in) if (f.isDirectory()) { if (!f.getName().equals("Log")) tree(f, to); } else to.add(f);
    }
    /** An APK that was chosen, or a file with several of them in it (.xapk, .apks, .apkm). */
    void add(InputStream in, long size, Progress p) throws IOException, Problem {
        base.mkdirs();
        File got = new File(base, "chosen");
        long[] done = { 0 };
        copy(in, got, -1, "Copying the game's app", done, size, p);
        try (ZipFile z = new ZipFile(got)) {
            List<ZipEntry> inner = new ArrayList<>();
            for (Enumeration<? extends ZipEntry> it = z.entries(); it.hasMoreElements(); ) { ZipEntry e = it.nextElement(); if (!e.isDirectory() && e.getName().endsWith(".apk")) inner.add(e); }
            if (z.getEntry("AndroidManifest.xml") == null) {
                if (inner.isEmpty()) throw new Problem("That is not an APK file.");
                for (ZipEntry e : inner) try (InputStream i = z.getInputStream(e)) { copy(i, new File(base, new File(e.getName()).getName()), e.getSize(), "Unpacking the game's app", done, 0, p); }
                return;
            }
            boolean main = z.getEntry("assets/Engine.mpk") != null, libs = false;
            for (String a : new String[] { "arm64-v8a", "x86_64", "armeabi-v7a" }) libs |= z.getEntry("lib/" + a + "/libGame.so") != null;
            if (!main && !libs) throw new Problem("That APK is not Destiny: Rising, or a part of it that is not needed.");
            File to = new File(base, main ? "base.apk" : "part.apk");
            to.delete();
            if (!got.renameTo(to)) throw new IOException(to + " cannot be written");
        } catch (ZipException e) { throw new Problem("That file is not a complete APK."); }
        finally { got.delete(); }
    }

    static void note(File f, String s) {
        try (FileWriter w = new FileWriter(f, true)) { w.write(s + "\n"); } catch (IOException e) { /* nobody to tell */ }
    }
    static String read(File f, int max) {
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
            byte[] b = new byte[(int) Math.min(r.length(), max)];
            r.seek(r.length() - b.length);
            r.readFully(b);
            return new String(b, "UTF-8");
        } catch (IOException e) { return ""; }
    }
    static void copy(InputStream in, File to, long size, String what, long[] done, long all, Progress p) throws IOException {
        to.getParentFile().mkdirs();
        File part = new File(to.getPath() + ".part");
        try (OutputStream out = new FileOutputStream(part)) {
            byte[] b = new byte[1 << 20];
            long total = 0;
            for (int n; (n = in.read(b)) > 0; ) { out.write(b, 0, n); total += n; done[0] += n; if (p != null) p.at(what, done[0], all); }
            if (size >= 0 && total != size) throw new IOException(to.getName() + ": " + total + " of " + size + " bytes");
        }
        to.delete();
        if (!part.renameTo(to)) throw new IOException(to + " cannot be written");
    }
    private String mb(long n) { return n >= 1L << 30 ? String.format(Locale.US, "%.1f GB", n / 1e9) : Math.max(1, n / 1000000) + " MB"; }

    /** size and place of every file that belongs to the game, from list.txt in data.zip */
    private Map<String, Long> list(ZipFile z) throws IOException, Problem {
        ZipEntry e = z.getEntry("list.txt");
        if (e == null) throw new Problem("data.zip is not the one that MAKE PHONE FOLDER makes.");
        Map<String, Long> m = new LinkedHashMap<>();
        try (BufferedReader r = new BufferedReader(new InputStreamReader(z.getInputStream(e), "UTF-8"))) {
            for (String s; (s = r.readLine()) != null; ) { int i = s.indexOf(' '); if (i > 0) m.put(s.substring(i + 1), Long.parseLong(s.substring(0, i))); }
        }
        return m;
    }

    /** Everything up to the point where the game can start. */
    void prepare(Progress p) throws IOException, Problem {
        place();
        if (!fromPc()) { raw(p); return; }
        File zip = new File(base, "data.zip"), apk = new File(base, "base.apk");
        if (!apk.exists()) throw new Problem("base.apk is missing in the folder Lightkeeper on the phone.");
        ZipFile z;
        try { z = new ZipFile(zip); } catch (IOException e) { throw new Problem("data.zip is not complete. Copy it to the phone again."); }
        try {
            Map<String, Long> list = list(z);
            // The big packages lie in the folder itself and are moved to where the game expects them. All of them have to be complete before
            // the game sees any of it: it would throw its index away otherwise.
            List<String> missing = new ArrayList<>();
            for (Map.Entry<String, Long> e : list.entrySet()) {
                if (!e.getKey().endsWith(".mpk")) continue;
                File to = new File(base, e.getKey()), from = new File(base, to.getName());
                if (from.exists() && from.length() == e.getValue()) {
                    to.getParentFile().mkdirs();
                    if (to.exists()) to.delete();
                    if (!from.renameTo(to)) throw new Problem(from.getName() + " could not be moved to " + to.getParent());
                }
                if (!to.exists() || to.length() != e.getValue())
                    missing.add(to.getName() + (from.exists() ? " (" + mb(from.length()) + " of " + mb(e.getValue()) + " so far)" : " (" + mb(e.getValue()) + ")"));
            }
            Long want = list.get("base.apk");
            if (want != null && apk.length() != want) missing.add("base.apk (" + mb(apk.length()) + " of " + mb(want) + " so far)");
            if (!missing.isEmpty()) throw new Problem("Not all files are on the phone yet. Still to come:\n" + android.text.TextUtils.join("\n", missing));

            long all = 0;
            String mark = zip.length() + " " + zip.lastModified() + " " + apk.length() + " " + apk.lastModified();
            boolean known = mark.equals(read(new File(home, "ready.txt"), 200).trim());
            List<ZipEntry> todo = new ArrayList<>();
            for (Enumeration<? extends ZipEntry> it = z.entries(); it.hasMoreElements(); ) {
                ZipEntry e = it.nextElement();
                String n = e.getName();
                if (e.isDirectory() || n.equals("list.txt") || n.contains("..")) continue;
                File to = n.startsWith("runtime/") ? new File(srv, n) : new File(base, n);
                boolean index = n.startsWith("files/LocalData/Patch/") && (n.endsWith(".mpkinfo") || n.contains("patchlist") || n.contains("patchmd5"));
                boolean own = n.equals("runtime/gate_db.json") || n.equals("runtime/mod_menu.json");  // the save and the mods: the phone's own go on
                if (to.exists() && (own || (index || !known) && to.length() == e.getSize() || known && !index)) continue;
                todo.add(e);
                all += e.getSize();
            }
            List<String[]> parts = parts();
            try (ZipFile a = new ZipFile(apk)) {
                List<String[]> need = new ArrayList<>();
                for (String[] q : parts) {
                    ZipEntry e = a.getEntry(q[0]);
                    if (e == null) throw new Problem("base.apk has no " + q[0] + ": it is not the game's app, or not for this phone.");
                    File to = new File(q[1]);
                    if (known && to.exists() && to.length() == e.getSize()) continue;
                    need.add(q);
                    all += e.getSize();
                }
                long free = new StatFs(home.getPath()).getAvailableBytes();
                if (free < all + (300L << 20)) throw new Problem("The phone needs " + mb(all + (300L << 20) - free) + " more free space.");
                long[] done = { 0 };
                for (ZipEntry e : todo) {
                    String n = e.getName();
                    try (InputStream in = z.getInputStream(e)) { copy(in, n.startsWith("runtime/") ? new File(srv, n) : new File(base, n), e.getSize(), "Unpacking the game's data", done, all, p); }
                }
                for (String[] q : need) {
                    ZipEntry e = a.getEntry(q[0]);
                    try (InputStream in = a.getInputStream(e)) { copy(in, new File(q[1]), e.getSize(), "Unpacking the game's app", done, all, p); }
                }
            } catch (ZipException e) { throw new Problem("base.apk is not complete. Copy it to the phone again."); }
            for (Map.Entry<String, Long> e : list.entrySet())  // folders that the game wants to find
                if (e.getKey().endsWith("/")) new File(base, e.getKey()).mkdirs();
            own(p);
            new File(srv, "runtime/game.txt").delete();
            new File(srv, "runtime/taken.txt").delete();  // the server has the files of the PC now
            try (FileWriter w = new FileWriter(new File(home, "ready.txt"))) { w.write(mark); }
        } finally { z.close(); }
    }
    static String arch() { return android.os.Build.SUPPORTED_ABIS[0].startsWith("x86") ? "x86_64" : "arm64-v8a"; }

    /** The server and its Python, from this app. */
    private void own(Progress p) throws IOException {
        String now;
        try { now = "" + context.getPackageManager().getPackageInfo(context.getPackageName(), 0).lastUpdateTime; } catch (Exception e) { now = "?"; }
        File mark = new File(home, "app.txt");
        if (now.equals(read(mark, 100).trim())) return;
        long[] done = { 0 };
        try (InputStream in = context.getAssets().open("python.zip")) { copy(in, new File(home, "python.zip"), -1, "Unpacking the server", done, 0, p); }
        delete(new File(srv, "server"));
        try (ZipInputStream z = new ZipInputStream(context.getAssets().open("server.zip"))) {
            for (ZipEntry e; (e = z.getNextEntry()) != null; ) if (!e.isDirectory()) copy(z, new File(srv, e.getName()), -1, "Unpacking the server", done, 0, p);
        }
        for (String[] one : Mod.ALL) new Mod(this, one).old();
        new File(srv, "runtime").mkdirs();
        try (FileWriter w = new FileWriter(mark)) { w.write(now); }
    }
    static void delete(File f) {
        File[] in = f.listFiles();
        if (in != null) for (File x : in) delete(x);
        f.delete();
    }

    /** The game's own launcher stops if it takes the phone for an emulator. Its log says so, and the next start answers that question for it. True: that has just happened. */
    boolean learn() {
        File note = new File(state, "taken_for_emulator");
        File[] l = new File(game, "LocalData/Log").listFiles();
        if (l == null || note.exists()) return false;
        File last = null;
        for (File f : l) if (f.getName().startsWith("LauncherLog") && (last == null || f.lastModified() > last.lastModified())) last = f;
        if (last == null || !new File(state, "game.log").exists() || last.lastModified() < new File(context.getApplicationInfo().sourceDir).lastModified()) return false;
        String s = read(last, 4000).trim();
        if (!s.endsWith("------->missing-x86so-on-emulator")) return false;
        note(note, "1");
        return true;
    }

    /** All that helps to find out what went wrong, in one file. */
    File logs() throws IOException {
        File out = new File(context.getCacheDir(), "lightkeeper-log.zip");
        try (ZipOutputStream z = new ZipOutputStream(new FileOutputStream(out))) {
            add(z, "phone.txt", phone().getBytes("UTF-8"));
            for (String n : new String[] { "game.log", "game.before.log", "overlay.txt" }) add(z, n, read(new File(state, n), 6 << 20).getBytes("UTF-8"));
            for (String n : new String[] { "mod_menu.json", "graphics.json" }) add(z, n, read(new File(srv, "runtime/" + n), 1 << 16).getBytes("UTF-8"));
            for (String n : new String[] { "lightkeeper_mods.log", "lightkeeper_graphics.log", "lightkeeper_graphics.json" }) add(z, n, read(new File(Environment.getExternalStorageDirectory(), n), 1 << 18).getBytes("UTF-8"));
            add(z, "taking.txt", taken().getBytes("UTF-8"));
            add(z, "server.txt", read(new File(srv, "runtime/server.out.txt"), 2 << 20).getBytes("UTF-8"));
            File[] l = new File(game, "LocalData/Log").listFiles();
            if (l != null) {
                Arrays.sort(l, new Comparator<File>() { @Override public int compare(File a, File b) { return Long.compare(b.lastModified(), a.lastModified()); } });
                for (int i = 0; i < l.length && i < 3; i++) add(z, "launcher-" + i + ".txt", read(l[i], 1 << 20).getBytes("UTF-8"));
            }
            exits(z);
        }
        return out;
    }
    private static void add(ZipOutputStream z, String name, byte[] b) throws IOException { z.putNextEntry(new ZipEntry(name)); z.write(b); z.closeEntry(); }
    private String phone() {
        StringBuilder s = new StringBuilder();
        for (String[] one : Mod.ALL) s.append("mod ").append(one[0]).append(": ").append(new Mod(this, one).there()).append('\n');
        s.append(android.os.Build.MANUFACTURER).append(' ').append(android.os.Build.MODEL).append(", Android ").append(android.os.Build.VERSION.RELEASE).append(" (").append(android.os.Build.VERSION.SDK_INT)
         .append("), ").append(android.os.Build.DISPLAY).append(", ").append(Arrays.toString(android.os.Build.SUPPORTED_ABIS)).append("\nfree: ").append(mb(new StatFs(home.getPath()).getAvailableBytes())).append('\n');
        for (File d : new File[] { base, new File(game, "LocalData/Patch"), new File(home, "lib"), new File(state, "assets"), new File(srv, "runtime") }) {
            s.append(d).append('\n');
            File[] in = d.listFiles();
            if (in != null) for (File f : in) s.append("  ").append(f.length()).append(' ').append(f.getName()).append(f.isDirectory() ? "/" : "").append('\n');
        }
        return s.toString();
    }
    /** What Android itself knows about why the game or the server has ended (Android 11 and later). */
    private void exits(ZipOutputStream z) throws IOException {
        try {
            Object am = context.getSystemService(Context.ACTIVITY_SERVICE);
            List<?> l = (List<?>) am.getClass().getMethod("getHistoricalProcessExitReasons", String.class, int.class, int.class).invoke(am, null, 0, 8);
            StringBuilder s = new StringBuilder();
            int k = 0;
            for (Object o : l) {
                s.append(o).append('\n');
                InputStream in = (InputStream) o.getClass().getMethod("getTraceInputStream").invoke(o);
                if (in == null || k > 2) continue;
                ByteArrayOutputStream b = new ByteArrayOutputStream();
                byte[] c = new byte[65536];
                for (int n; (n = in.read(c)) > 0 && b.size() < 4 << 20; ) b.write(c, 0, n);
                in.close();
                add(z, "trace-" + k++ + ".bin", b.toByteArray());
            }
            add(z, "exits.txt", s.toString().getBytes("UTF-8"));
        } catch (ReflectiveOperationException | RuntimeException e) { /* an older Android */ }
    }
}

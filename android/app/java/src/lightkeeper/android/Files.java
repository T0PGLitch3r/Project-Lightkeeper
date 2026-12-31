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
    /**
     * The game's files are in Android/obb/lightkeeper.android: this app may always write there, and no other app can. Android deletes that folder together
     * with the app. What was made on a PC (data.zip) stays in the folder Lightkeeper next to Download, where it was copied to.
     */
    private void place() {
        File obb = context.getObbDir();
        base = obb == null || new File(visible(), "data.zip").exists() ? visible() : obb;
        game = new File(base, "files");
    }
    /** The folder that the player sees. What he puts in there goes to the other one. */
    static File visible() { return new File(Environment.getExternalStorageDirectory(), "Lightkeeper"); }

    /** All files below `from`, one after the other: each is deleted there when it is here. So it needs little space, and can be interrupted. */
    private void move(File from, File to, String what, Progress p) throws IOException, Problem {
        if (!to.exists()) { to.getParentFile().mkdirs(); if (from.renameTo(to)) return; }  // at once, if both are on the same part of the storage
        List<File> l = new ArrayList<>();
        if (from.isFile()) l.add(from); else all(from, l);
        long all = 0, most = 0;
        for (File f : l) { all += f.length(); most = Math.max(most, f.length()); }
        room(most);
        long[] done = { 0 };
        for (File f : l) {
            File t = f.equals(from) ? to : new File(to, f.getPath().substring(from.getPath().length() + 1));
            long size = f.length();
            if (!t.exists() || t.length() != size || size < BIG) {
                try (InputStream in = new FileInputStream(f)) { copy(in, t, size, what, done, all, p); }
                if (size >= BIG) try (RandomAccessFile x = new RandomAccessFile(t, "rw")) { x.getFD().sync(); }  // really there, before the other one goes
            } else done[0] += size;
            if (!f.delete()) throw new IOException(f + " cannot be deleted");
        }
        delete(from);  // the empty folders
    }
    private static void all(File d, List<File> to) {
        File[] in = d.listFiles();
        if (in != null) for (File f : in) if (f.isDirectory()) all(f, to); else to.add(f);
    }
    /** What is in the folder Lightkeeper, from an earlier version of the app or from the player, comes to where the game's files are now. */
    private void bring(Progress p) throws IOException, Problem {
        File from = visible(), mark = new File(base, "moving");
        if (from.equals(base)) return;
        base.mkdirs();
        String what = "Moving the game's files to Android/obb";
        File files = mark.exists() ? new File(read(mark, 4000).trim()) : find(base) == null ? find(from) : null;
        if (files != null) {
            if (new File(from, "unfinished").exists()) { try (FileWriter w = new FileWriter(unfinished())) { w.write("1"); } }
            try (FileWriter w = new FileWriter(mark)) { w.write(files.getPath()); }
            if (files.exists()) move(files, game, what, p);
            new File(from, "unfinished").delete();
            if (!mark.delete()) throw new IOException(mark + " cannot be deleted");
        }
        File[] in = from.listFiles(), packs = new File(from, "obb").listFiles();
        if (in != null) for (File f : in) if (f.isFile() && (f.getName().endsWith(".apk") || f.getName().endsWith(".obb"))) move(f, new File(base, f.getName()), what, p);
        if (packs != null) { for (File f : packs) if (f.isFile()) move(f, new File(base, "obb/" + f.getName()), what, p); new File(from, "obb").delete(); }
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
    /** Which files the server has: those of this version of the game, made from this list (server/wanted.json). One more when the list grows. */
    private String made() { return version() + " list 2"; }
    boolean untaken() {
        return !fromPc() && !(read(new File(srv, "runtime/taken.txt"), 4000).trim().equals(made()) && new File(srv, "runtime/tables/SpaceData.json").exists());
    }
    /** The next start of the game makes them, or plays as always. */
    void take(boolean on) throws IOException {
        File here = new File(state, "take"), there = new File(srv, "runtime/take");
        new File(srv, "runtime/taking.txt").delete();
        if (!on) { here.delete(); there.delete(); return; }
        for (File f : new File[] { there, here }) { f.getParentFile().mkdirs(); try (FileWriter w = new FileWriter(f)) { w.write(made()); } }
    }
    /** The game had not downloaded all of its places when the server's files were made: "how many of how many" of its level scripts, or "". */
    String partial() { return fromPc() ? "" : read(new File(srv, "runtime/partial.txt"), 100).trim(); }
    /** The files are from this phone, so they can be brought up to date from the game (fetch). */
    boolean own() { return !fromPc() && packs(game).length > 0; }
    boolean taking() { return new File(state, "take").exists(); }
    String taken() { return read(new File(srv, "runtime/taking.txt"), 1000).trim(); }

    private static final java.util.regex.Pattern PACK = java.util.regex.Pattern.compile("(?:.*/)?((?:Engine|Resources)\\d*\\.mpk(?:info)?)");
    /** A file of the game's app: in a zip (start -1: compressed), or a file of its own. */
    private static final class Part {
        final File in; final String name; final long start, size;
        Part(File in, String name, long start, long size) { this.in = in; this.name = name; this.start = start; this.size = size; }
    }
    /** What the game's app holds of what we need, from the list at the end of the zip. */
    private static Map<String, Part> inside(File zip) throws IOException {
        Map<String, Part> m = new LinkedHashMap<>();
        try (RandomAccessFile f = new RandomAccessFile(zip, "r")) {
            byte[] b = new byte[(int) Math.min(f.length(), 22 + 65535)];
            f.seek(f.length() - b.length);
            f.readFully(b);
            java.nio.ByteBuffer n = java.nio.ByteBuffer.wrap(b).order(java.nio.ByteOrder.LITTLE_ENDIAN);
            int e = b.length - 22;
            while (e >= 0 && n.getInt(e) != 0x06054b50) e--;
            if (e < 0) throw new ZipException("no end");
            long size = n.getInt(e + 12) & 0xffffffffL, at = n.getInt(e + 16) & 0xffffffffL;
            if (at == 0xffffffffL && e >= 20 && n.getInt(e - 20) == 0x07064b50) {  // more than 4 GB
                byte[] w = new byte[56];
                f.seek(n.getLong(e - 12));
                f.readFully(w);
                java.nio.ByteBuffer q = java.nio.ByteBuffer.wrap(w).order(java.nio.ByteOrder.LITTLE_ENDIAN);
                size = q.getLong(40);
                at = q.getLong(48);
            }
            if (size > 256 << 20) throw new ZipException("too long a list");
            byte[] l = new byte[(int) size], h = new byte[30];
            f.seek(at);
            f.readFully(l);
            n = java.nio.ByteBuffer.wrap(l).order(java.nio.ByteOrder.LITTLE_ENDIAN);
            for (int i = 0; i + 46 <= l.length && n.getInt(i) == 0x02014b50; ) {
                int name = n.getShort(i + 28) & 0xffff, extra = n.getShort(i + 30) & 0xffff, note = n.getShort(i + 32) & 0xffff;
                String s = new String(l, i + 46, name, "UTF-8");
                long packed = n.getInt(i + 20) & 0xffffffffL, whole = n.getInt(i + 24) & 0xffffffffL, start = n.getInt(i + 42) & 0xffffffffL;
                for (int x = i + 46 + name, end = x + extra; x + 4 <= end; x += 4 + (n.getShort(x + 2) & 0xffff)) if (n.getShort(x) == 1) {
                    int y = x + 4;
                    if (whole == 0xffffffffL) { whole = n.getLong(y); y += 8; }
                    if (packed == 0xffffffffL) { packed = n.getLong(y); y += 8; }
                    if (start == 0xffffffffL) start = n.getLong(y);
                }
                java.util.regex.Matcher q = PACK.matcher(s);
                if (q.matches() || s.startsWith("lib/") && s.endsWith(".so")) {
                    long data = -1;
                    if (n.getShort(i + 10) == 0) {
                        f.seek(start);
                        f.readFully(h);
                        data = start + 30 + ((h[26] & 255) | (h[27] & 255) << 8) + ((h[28] & 255) | (h[29] & 255) << 8);
                    }
                    m.put(q.matches() ? q.group(1) : s, new Part(zip, s, data, whole));
                }
                i += 46 + name + extra + note;
            }
        }
        return m;
    }
    /** The game's app: every .apk and .obb in the folder, and the app itself if it is installed. It can be in several parts, and packages can lie next to it. */
    private List<File> apps() {
        List<File> l = new ArrayList<>();
        for (File d : new File[] { base, new File(base, "obb"), new File(Environment.getExternalStorageDirectory(), "Android/obb/" + GAME) }) {
            File[] in = d.listFiles();
            if (in == null) continue;
            Arrays.sort(in);
            for (File f : in) if (f.isFile() && (f.getName().endsWith(".apk") || f.getName().endsWith(".obb") || !d.equals(base) && PACK.matcher(f.getName()).matches())) l.add(f);
        }
        try {
            android.content.pm.ApplicationInfo i = context.getPackageManager().getApplicationInfo(GAME, 0);
            l.add(new File(i.sourceDir));
            if (i.splitSourceDirs != null) for (String s : i.splitSourceDirs) l.add(new File(s));
        } catch (android.content.pm.PackageManager.NameNotFoundException e) { /* not installed */ }
        return l;
    }
    /** What the game needs of its app: {name in it, file}. data.zip goes with a base.apk that has only these. */
    private List<String[]> parts() {
        List<String[]> l = new ArrayList<>();
        for (String s : LIBS) l.add(new String[] { "lib/" + arch() + "/" + s, new File(home, "lib/" + s).getPath() });
        for (String s : new String[] { "Engine.mpk", "Engine.mpkinfo", "Resources.mpk", "Resources.mpkinfo" }) l.add(new String[] { "assets/" + s, new File(state, "assets/" + s).getPath() });
        return l;
    }
    /** How many bytes the packages Resources.mpk, Resources1.mpk, ... have together, as their index says: 20 bytes for each file in them. -1: unknown. */
    static long resources(File info) {
        try (RandomAccessFile f = new RandomAccessFile(info, "r")) {
            if (f.length() > 64 << 20) return -1;
            byte[] b = new byte[(int) f.length()];
            f.readFully(b);
            java.nio.ByteBuffer n = java.nio.ByteBuffer.wrap(b).order(java.nio.ByteOrder.LITTLE_ENDIAN);
            int count = n.getInt(4);
            if (n.getInt(0) != 2 || count < 0 || 24 + 20L * count != b.length) return -1;
            long all = 0;
            for (int i = 0; i < count; i++) all += n.getInt(8 + 20 * i) & 0xffffffffL;
            return all;
        } catch (IOException | RuntimeException e) { return -1; }
    }
    /** Packages of the app are missing that the installed game keeps in Android/obb: only those have to be fetched. */
    private boolean obb;
    boolean onlyObb() { return obb; }
    private void unpack(Progress p) throws IOException, Problem {
        obb = false;
        List<File> apps = apps();
        StringBuilder which = new StringBuilder("2 ");  // counts up when something else is taken out of them
        for (File f : apps) which.append(f.getPath()).append(' ').append(f.length()).append(' ');
        File mark = new File(home, "game.txt"), assets = new File(state, "assets"), where = new File(assets, "where.txt");
        boolean there = true;
        for (String[] q : parts()) there &= new File(q[1]).exists() || q[0].endsWith(".mpk") && read(where, 1 << 16).contains(q[0].substring(7) + "\t");
        for (String s : read(where, 1 << 16).split("\n")) { String[] q = s.split("\t"); there &= q.length < 4 || new File(q[3]).exists(); }
        String old = read(mark, 1 << 16).trim();
        if (there && old.startsWith("2 ") && (apps.isEmpty() || which.toString().trim().equals(old))) return;  // it is unpacked, and may be gone since then
        Map<String, Part> have = new LinkedHashMap<>();
        for (File f : apps) {
            if (PACK.matcher(f.getName()).matches()) { if (!have.containsKey(f.getName())) have.put(f.getName(), new Part(f, null, 0, f.length())); continue; }
            try { for (Map.Entry<String, Part> e : inside(f).entrySet()) if (!have.containsKey(e.getKey())) have.put(e.getKey(), e.getValue()); }
            catch (IOException | RuntimeException e) { if (f.getName().endsWith(".apk") && f.getParentFile().equals(base)) throw new Problem(f.getName() + " is not complete. Add the game's APK again."); }
        }
        boolean other = have.containsKey("lib/x86_64/libGame.so") || have.containsKey("lib/arm64-v8a/libGame.so");
        for (String l : LIBS) if (!have.containsKey("lib/" + arch() + "/" + l))
            throw new Missing(true, other ? "This APK of the game is for another kind of phone. It needs the one with the part " + arch() + "." : "Now the game's app: choose its APK file. If the game is installed on this phone, that is not needed.");
        for (String[] q : parts()) if (q[0].startsWith("assets/") && !have.containsKey(q[0].substring(7)))
            throw new Missing(true, "A part of the game's app is missing (" + q[0] + "). If your APK came in several files, add the others too.");
        long all = 0;
        List<String> take = new ArrayList<>();
        StringBuilder stays = new StringBuilder();
        for (Map.Entry<String, Part> e : have.entrySet()) {
            Part x = e.getValue();
            boolean pack = PACK.matcher(e.getKey()).matches();
            if (!pack && !e.getKey().equals("lib/" + arch() + "/" + LIBS[0]) && !e.getKey().equals("lib/" + arch() + "/" + LIBS[1])) continue;
            if (pack && x.start >= 0 && x.size >= 64 << 20) stays.append(e.getKey()).append('\t').append(x.start).append('\t').append(x.size).append('\t').append(x.in.getPath()).append('\n');  // the game reads it where it is
            else { take.add(e.getKey()); all += x.size; }
        }
        room(all);
        mark.delete();
        delete(assets);
        assets.mkdirs();
        long[] done = { 0 };
        for (String n : take) {
            Part x = have.get(n);
            File to = n.startsWith("lib/") ? new File(home, "lib/" + new File(n).getName()) : new File(assets, n);
            if (x.name == null) try (InputStream in = new FileInputStream(x.in)) { copy(in, to, x.size, "Unpacking the game's app", done, all, p); }
            else try (ZipFile z = new ZipFile(x.in); InputStream in = z.getInputStream(z.getEntry(x.name))) { copy(in, to, x.size, "Unpacking the game's app", done, all, p); }
        }
        try (FileWriter w = new FileWriter(where)) { w.write(stays.toString()); }
        long want = resources(new File(assets, "Resources.mpkinfo")), got = 0;
        for (Map.Entry<String, Part> e : have.entrySet()) if (e.getKey().startsWith("Resources") && e.getKey().endsWith(".mpk")) got += e.getValue().size;
        if (got < want) {
            obb = true;
            throw new Missing(false, "Some of the game's own packages are still missing (" + mb(want - got) + "). The game keeps them in Android/obb/" + GAME + ". Lightkeeper can get them the same way as the others, or choose that folder yourself. " +
                "If you added an APK by hand, it may have been only a part of the game.");
        }
        try (FileWriter w = new FileWriter(mark)) { w.write(which.toString().trim()); }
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
        bring(p);
        List<Integer> parts = Backup.missing(new File(base, "restoring"));
        if (!parts.isEmpty()) throw new Missing(false, "The backup is not complete on this phone yet. Still to come: part " + android.text.TextUtils.join(", ", parts) + ". Press \"Restore a backup\" and choose them.");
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

    // ---- the backup (Backup.java) ----
    /** One for each size of the parts, so that a backup to one place can go on after one to another. */
    File list(Cloud c) { return new File(home, "backup" + (c.most == Cloud.ALL[0].most ? "" : "-" + (c.most >> 20)) + "/list.txt"); }
    private File list() { return list(Cloud.now(context)); }
    private String key() {
        StringBuilder s = new StringBuilder(version());
        for (File f : apps()) s.append(' ').append(f.getPath()).append(' ').append(f.length());
        return s.toString();
    }
    /** The one that was made last, if the game is still the same and it is not older than three days; null: a new one has to be made. */
    Backup backup() {
        Backup b = Backup.load(list(), Cloud.now(context).most);
        return b != null && b.key.equals(key()) && System.currentTimeMillis() - list().lastModified() < 3 * 86400000L ? b : null;
    }
    private static boolean left(String name) { return name.startsWith("LocalData/Log/") || name.startsWith("Global.VkPipeline") || name.contains("/Global.VkPipeline") || name.endsWith(".part") || name.contains("\n") || name.contains("\t"); }
    /** Makes the list of all that is in it. What the game may change is copied, and the rest read where it is. */
    Backup backup(Progress p) throws IOException, Problem {
        File dir = list().getParentFile(), index = new File(home, "index");
        delete(dir);
        dir.mkdirs();
        Backup b = new Backup();
        b.most = Cloud.now(context).most;
        b.id = new java.text.SimpleDateFormat("yyyy-MM-dd HHmmss", Locale.US).format(new Date());
        List<File> l = new ArrayList<>();
        all(game, l);
        Collections.sort(l);
        List<String> names = new ArrayList<>();
        List<File> from = new ArrayList<>();
        long small = 0;
        for (File f : l) {
            String n = f.getPath().substring(game.getPath().length() + 1);
            if (left(n)) continue;
            File first = new File(index, f.getName());
            if (n.equals(PATCH + "/" + f.getName()) && first.exists()) f = first;  // as it was before the game has cut it
            names.add("files/" + n);
            from.add(f);
            if (f.length() < BIG) small += f.length();
        }
        File save = new File(srv, "runtime/gate_db.json");
        if (save.exists()) { names.add("save/gate_db.json"); from.add(save); small += save.length(); }
        room(small);
        long[] done = { 0 };
        for (int i = 0; i < from.size(); i++) {
            File f = from.get(i);
            if (f.length() < BIG) { File c = new File(dir, "data/" + i); try (InputStream in = new FileInputStream(f)) { copy(in, c, -1, "Getting the backup ready", done, small, p); } f = c; }
            b.add(names.get(i), f);
        }
        // The parts of the app that hold something we need, as in unpack()
        Set<String> have = new HashSet<>(), used = new HashSet<>();
        for (File f : apps()) {
            boolean needed = false, loose = PACK.matcher(f.getName()).matches();
            if (loose) needed = have.add(f.getName());
            else try { for (String n : inside(f).keySet()) if (PACK.matcher(n).matches() || n.equals("lib/" + arch() + "/" + LIBS[0]) || n.equals("lib/" + arch() + "/" + LIBS[1])) needed |= have.add(n); } catch (IOException | RuntimeException e) { continue; }
            if (!needed) continue;
            String n = f.getName();
            while (!used.add(n)) n = "2" + n;
            b.add((loose || n.endsWith(".obb") ? "obb/" : "app/") + n, f);
        }
        for (String x : LIBS) if (!have.contains("lib/" + arch() + "/" + x)) throw new Missing(true, "The game's app is no longer there, so the backup would not be complete. Install Destiny: Rising again, or choose its APK.");
        b.key = key();
        b.sum(p);
        b.save(list());
        return b;
    }
    /** Whether the part of this name is here already, from a restore that was not finished. */
    boolean restored(String name) {
        File mark = new File(base, "restoring");
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("Lightkeeper backup (.+) part (\\d+) of \\d+.*").matcher(name);
        return m.matches() && read(mark, 1 << 16).startsWith(m.group(1) + "\n") && !Backup.missing(mark).contains(Integer.parseInt(m.group(2)));
    }
    /** One part of a backup. True: that was the last one that was missing. */
    boolean restore(InputStream in, boolean first, Progress p) throws IOException, Problem {
        if (!Backup.restore(in, base, first, new Backup.Room() { @Override public void need(long n) throws Problem { room(n); } }, p)) return false;
        File save = new File(base, "save/gate_db.json"), mine = new File(srv, "runtime/gate_db.json");
        if (save.exists() && !mine.exists()) { mine.getParentFile().mkdirs(); try (InputStream i = new FileInputStream(save)) { copy(i, mine, save.length(), "Restoring the save", new long[1], 0, null); } }
        delete(save.getParentFile());
        new File(home, "index.txt").delete();
        unfinished().delete();
        new File(base, "restoring").delete();
        return true;
    }

    // ---- straight out of Android/data ----
    private static final String LIST = "am force-stop " + GAME + " >/dev/null 2>&1; cd \"$1\" || exit 1; find . -type f -exec stat -c '%s %n' {} +; echo LKend";
    // Each file as "LK size" and its bytes. Everything goes in as arguments: what is written to a command of Shizuku can stay in its buffer
    private static final String GIVE = "cd \"$1\" || exit 1; shift; for f; do if [ -r \"$f\" ]; then printf 'LK%s\\n' \"$(stat -c %s \"$f\")\"; cat \"$f\"; else printf 'LK-1\\n'; fi; done",
        DROP = "cd \"$1\" || exit 1; rm -f \"$2\"; echo LKend";
    private static final long BIG = 100L << 20;
    static String line(InputStream in) throws IOException {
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
    /** The packages that belong to the game's app and lie in Android/obb. */
    private void fetchObb(Source by, Progress p) throws IOException, Problem {
        String from = new File(Environment.getExternalStorageDirectory(), "Android/obb/" + GAME).getPath();
        Map<String, Long> list = new LinkedHashMap<>();
        try (Command c = by.run("sh", "-c", LIST, "sh", from)) {
            InputStream in = new BufferedInputStream(c.from(), 1 << 16);
            for (String s; (s = line(in)) != null && !s.equals("LKend"); ) {
                int i = s.indexOf(" ./");
                if (i > 0 && (s.endsWith(".obb") || PACK.matcher(s.substring(i + 3)).matches())) list.put(s.substring(i + 3), Long.parseLong(s.substring(0, i)));
            }
        }
        long all = 0;
        for (Iterator<Map.Entry<String, Long>> it = list.entrySet().iterator(); it.hasNext(); ) { Map.Entry<String, Long> e = it.next(); if (new File(base, "obb/" + new File(e.getKey()).getName()).length() == e.getValue()) it.remove(); else all += e.getValue(); }
        room(all);
        long[] done = { 0 };
        for (Map.Entry<String, Long> e : list.entrySet()) try (Command c = by.run("sh", "-c", GIVE, "sh", from, e.getKey())) {
            InputStream in = new BufferedInputStream(c.from(), 1 << 18);
            if (!("LK" + e.getValue()).equals(line(in))) throw new Problem(e.getKey() + " could not be read. Try it again.");
            copy(new Piece(in, e.getValue()), new File(base, "obb/" + new File(e.getKey()).getName()), e.getValue(), "Getting the game's own packages", done, all, p);
        }
        if (obb && list.isEmpty()) throw new Problem("There is nothing in Android/obb/" + GAME + " either. Please send the log: it says what the game's app holds.");
    }
    /** Where the game keeps what it has downloaded. */
    static File original() { return new File(Environment.getExternalStorageDirectory(), "Android/data/" + GAME + "/files"); }
    /**
     * All of the game's files, with the help of somebody who may read them. What is there already is not read again, so it goes on after an interruption.
     * move: each big package is deleted there as soon as it is here, so that it never takes the space twice.
     */
    void fetch(Source by, boolean move, Progress p) throws IOException, Problem {
        if (obb) { fetchObb(by, p); return; }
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
        if (!unfinished) {
            long theirs = 0, ours = 0;
            for (Map.Entry<String, Long> e : list.entrySet()) if (e.getKey().startsWith(PATCH + "/") && e.getKey().endsWith(".mpk")) theirs += e.getValue();
            for (File f : packs(game)) ours += f.length();
            if (theirs < ours) throw new Problem("The game itself has fewer files now (" + mb(theirs) + ") than Lightkeeper has already (" + mb(ours) + "). Let the game download everything first. Nothing was changed.");
        }
        long all = 0, most = 0, old = 0;
        List<String> todo = new ArrayList<>(), gone = new ArrayList<>();
        for (Map.Entry<String, Long> e : list.entrySet()) {
            File to = new File(game, e.getKey());
            boolean index = !unfinished && e.getKey().startsWith(PATCH + "/") && !e.getKey().endsWith(".mpk");  // in an update these can differ without being of another size
            boolean here = to.exists() && to.length() == e.getValue() && !index;
            if (!here) { todo.add(e.getKey()); all += e.getValue(); old += to.length(); most = Math.max(most, e.getValue()); }
            else if (unfinished && move && e.getValue() >= BIG) gone.add(e.getKey());
        }
        room(move ? Math.min(all, most + (200L << 20)) : Math.min(all, all - old + most));
        base.mkdirs();
        new File(base, "restoring").delete();  // another way was chosen
        try (FileWriter w = new FileWriter(unfinished())) { w.write("1"); }
        if (!unfinished) for (String n : todo) if (n.startsWith(PATCH + "/") && list.get(n) < BIG) new File(game, n).delete();  // so that they are not taken for new ones after an interruption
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
        fetchObb(by, p);
        new File(home, "index.txt").delete();
        if (!unfinished().delete()) throw new IOException(unfinished() + " cannot be deleted");
    }
    private static void drop(Source by, String from, String name) throws IOException {
        try (Command c = by.run("sh", "-c", DROP, "sh", from, name)) { line(c.from()); }
    }
    private File unfinished() { return new File(base, "unfinished"); }

    /** A folder with the packages of Android/obb that was chosen by hand. True: that is what it was. */
    boolean addObb(File from, Progress p) throws IOException, Problem {
        File[] in = from.listFiles();
        List<File> l = new ArrayList<>();
        long all = 0;
        if (in != null) for (File f : in) if (f.isFile() && (f.getName().endsWith(".obb") || PACK.matcher(f.getName()).matches())) { l.add(f); all += f.length(); }
        if (l.isEmpty()) return false;
        if (p == null) return true;
        room(all);
        long[] done = { 0 };
        for (File f : l) try (InputStream i = new FileInputStream(f)) { copy(i, new File(base, "obb/" + f.getName()), f.length(), "Copying the game's own packages", done, all, p); }
        return true;
    }

    /** The game's folder from another place on the phone. Moving takes no space and no time; copying goes on where it was interrupted. */
    void add(File from, boolean move, Progress p) throws IOException, Problem {
        base.mkdirs();
        new File(base, "restoring").delete();
        if (move) {
            if (packs(game).length == 0) delete(game);  // nothing of the game in it
            try (FileWriter w = new FileWriter(unfinished())) { w.write("1"); }
            move(from, game, "Moving the game's files", p);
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

            new File(state, "assets/where.txt").delete();
            new File(home, "game.txt").delete();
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
        for (File f : apps()) {
            s.append("app ").append(f.getPath()).append(' ').append(f.length()).append('\n');
            if (!PACK.matcher(f.getName()).matches()) try { for (Map.Entry<String, Part> e : inside(f).entrySet()) s.append("  ").append(e.getValue().name).append(' ').append(e.getValue().size).append(e.getValue().start < 0 ? " compressed" : "").append('\n'); }
            catch (IOException | RuntimeException e) { s.append("  ").append(e).append('\n'); }
        }
        s.append("resources: ").append(resources(new File(state, "assets/Resources.mpkinfo"))).append("\nwhere:\n").append(read(new File(state, "assets/where.txt"), 1 << 16)).append('\n');
        for (File d : new File[] { base, new File(base, "obb"), new File(game, "LocalData/Patch"), new File(home, "lib"), new File(state, "assets"), new File(srv, "runtime") }) {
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

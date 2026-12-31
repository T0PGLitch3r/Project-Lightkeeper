package lightkeeper.android;

import java.io.*;
import java.util.*;
import java.util.zip.CRC32;

/**
 * A backup of the player's own game: its files, the parts of its app that are needed, and the save. It is one long row of files, cut into at most six
 * parts, or more if the place takes no large files (Cloud.java). No part is ever a file of ours: Copier.java writes it to where the player wants it, or
 * Backups.java makes it while another app reads it, out of the files where they are. Only small files, which the game changes, are copied first.
 *
 * A part is text, then bytes: "LKBACKUP1", the backup's id, "part of start length checksum", the number of files, "size name" for each, and then
 * its piece of the row. So any part can be restored first, and what is missing is known.
 */
final class Backup {
    static long LEAST = 1L << 30;  // the size of a part: this, or twice, four times, ... as much. Not final: the test has smaller ones
    static final int MOST = 6;  // parts: the player is asked for a place for each
    private static final String MAGIC = "LKBACKUP1";
    static final class Entry {
        final String name; final long size, start; final File from;
        Entry(String name, long size, long start, File from) { this.name = name; this.size = size; this.start = start; this.from = from; }
    }
    final List<Entry> list = new ArrayList<>();
    String id, key;
    long all;
    long[] sums;
    long most = 4L << 30;  // for a part
    private long size() { long n = LEAST; while (n * MOST < all && n < most) n = Math.min(most, n * 2); return n; }

    void add(String name, File from) { long n = from.length(); list.add(new Entry(name, n, all, from)); all += n; }
    int parts() { return (int) Math.max(1, (all + size() - 1) / size()); }
    long length(int part) { return Math.min(size(), all - (part - 1) * size()); }
    String name(int part) { return String.format(Locale.US, "Lightkeeper backup %s part %02d of %02d.lkbackup", id, part, parts()); }
    byte[] head(int part) {
        StringBuilder s = new StringBuilder(MAGIC).append('\n').append(id).append('\n').append(part).append(' ').append(parts()).append(' ').append((part - 1) * size()).append(' ').append(length(part))
            .append(' ').append(sums[part - 1]).append('\n').append(list.size()).append('\n');
        for (Entry e : list) s.append(e.size).append(' ').append(e.name).append('\n');
        try { return s.toString().getBytes("UTF-8"); } catch (UnsupportedEncodingException e) { throw new IllegalStateException(e); }
    }

    /** Reads a part like a file. */
    final class Reader implements Closeable {
        private final byte[] head;
        private final long start, length;
        private int at;  // the entry that is open
        private RandomAccessFile file;
        Reader(int part, boolean whole) { head = whole ? head(part) : new byte[0]; start = (part - 1) * Backup.this.size(); length = length(part); }
        long size() { return head.length + length; }
        synchronized int read(long off, byte[] b, int n) throws IOException {
            int done = 0;
            n = (int) Math.min(n, size() - off);
            while (done < n) {
                long p = off + done;
                if (p < head.length) { int k = (int) Math.min(n - done, head.length - p); System.arraycopy(head, (int) p, b, done, k); done += k; continue; }
                p += start - head.length;
                Entry e = list.get(at);
                if (file == null || p < e.start || p >= e.start + e.size) {
                    close();
                    int lo = 0, hi = list.size() - 1;
                    while (lo < hi) { int mid = (lo + hi + 1) >>> 1; if (list.get(mid).start <= p) lo = mid; else hi = mid - 1; }  // the last one that starts here or before: not an empty one
                    at = lo;
                    e = list.get(at);
                    file = new RandomAccessFile(e.from, "r");
                    if (file.length() != e.size) throw new IOException(e.name + " has changed");
                }
                file.seek(p - e.start);
                int k = file.read(b, done, (int) Math.min(n - done, e.start + e.size - p));
                if (k <= 0) throw new IOException(e.name + " is shorter");
                done += k;
            }
            return done;
        }
        @Override public synchronized void close() throws IOException { if (file != null) file.close(); file = null; }
    }

    /** Writes a whole part. */
    void write(int part, OutputStream to, Files.Progress p, String what) throws IOException {
        byte[] b = new byte[1 << 20];
        try (Reader r = new Reader(part, true)) {
            for (long at = 0, n = r.size(); at < n; ) { int k = r.read(at, b, b.length); to.write(b, 0, k); at += k; p.at(what, at, n); }
        }
    }

    /** The checksums of all parts: read once before anything is sent. */
    void sum(Files.Progress p) throws IOException {
        sums = new long[parts()];
        byte[] b = new byte[1 << 20];
        long done = 0;
        for (int i = 1; i <= sums.length; i++) try (Reader r = new Reader(i, false)) {
            CRC32 c = new CRC32();
            long n = r.size();
            for (long at = 0; at < n; ) { int k = r.read(at, b, b.length); c.update(b, 0, k); at += k; done += k; p.at("Checking the files for the backup", done, all); }
            sums[i - 1] = c.getValue();
        }
    }
    void save(File to) throws IOException {
        try (Writer w = new OutputStreamWriter(new FileOutputStream(to), "UTF-8")) {
            w.write(id + "\n" + key.replace('\n', ' ') + "\n");
            for (long s : sums) w.write(s + " ");
            w.write("\n");
            for (Entry e : list) w.write(e.name + "\t" + e.from.getPath() + "\n");
        }
    }
    /** What save() has written; null if it is not there, its files are not as they were, or its parts have another size. */
    static Backup load(File from, long most) {
        try (BufferedReader r = new BufferedReader(new InputStreamReader(new FileInputStream(from), "UTF-8"))) {
            Backup b = new Backup();
            b.id = r.readLine();
            b.key = r.readLine();
            b.most = most;
            String[] s = r.readLine().trim().split(" ");
            for (String l; (l = r.readLine()) != null; ) { String[] q = l.split("\t"); File f = new File(q[1]); if (!f.exists()) return null; b.add(q[0], f); }
            b.sums = new long[s.length];
            for (int i = 0; i < s.length; i++) b.sums[i] = Long.parseLong(s[i]);
            return b.sums.length == b.parts() ? b : null;
        } catch (IOException | RuntimeException e) { return null; }
    }

    // ---- the way back ----
    /** Which parts are still to come, from the file `restoring`: the id, how many there are, and a line for each that is here. */
    static List<Integer> missing(File mark) {
        String[] s = Files.read(mark, 1 << 16).trim().split("\n");
        List<Integer> l = new ArrayList<>();
        if (s.length < 2) return l;
        for (int i = 1; i <= Integer.parseInt(s[1]); i++) l.add(i);
        for (int i = 2; i < s.length; i++) l.remove((Integer) Integer.parseInt(s[i]));
        return l;
    }
    /** What a place in the backup is on this phone. */
    private static File place(File base, String name) throws Files.Problem {
        for (String p : name.split("/", -1)) if (p.isEmpty() || p.equals(".") || p.equals("..")) throw new Files.Problem("That is not a backup of Lightkeeper.");
        if (name.startsWith("app/")) return new File(base, name.substring(4));
        if (name.startsWith("files/") || name.startsWith("obb/") || name.equals("save/gate_db.json")) return new File(base, name);
        throw new Files.Problem("This backup is from a newer version of Lightkeeper. Update the app first.");
    }
    interface Room { void need(long bytes) throws Files.Problem; }
    /** Puts one part where it belongs. first: another backup than the one that was begun may be begun with it. True: all parts are here. */
    static boolean restore(InputStream from, File base, boolean first, Room room, Files.Progress p) throws IOException, Files.Problem {
        InputStream in = new BufferedInputStream(from, 1 << 18);
        byte[] magic = new byte[MAGIC.length() + 1];
        for (int n = 0; n < magic.length; ) { int k = in.read(magic, n, magic.length - n); if (k < 0) break; n += k; }
        if (!new String(magic, "UTF-8").equals(MAGIC + "\n")) throw new Files.Problem("That file is not a backup of Lightkeeper. Its parts are called \"Lightkeeper backup ... part 01 of ....lkbackup\".");
        String id = Files.line(in);
        String[] h = String.valueOf(Files.line(in)).split(" ");
        List<Entry> list = new ArrayList<>();
        long all = 0;
        int part, of;
        long start, length, sum;
        try {
            part = Integer.parseInt(h[0]); of = Integer.parseInt(h[1]); start = Long.parseLong(h[2]); length = Long.parseLong(h[3]); sum = Long.parseLong(h[4]);
            for (int n = Integer.parseInt(Files.line(in)); n > 0; n--) { String s = Files.line(in); int i = s.indexOf(' '); list.add(new Entry(s.substring(i + 1), Long.parseLong(s.substring(0, i)), all, place(base, s.substring(i + 1)))); all += list.get(list.size() - 1).size; }
        } catch (RuntimeException e) { throw new Files.Problem("This part of the backup is damaged. Download it again."); }
        File mark = new File(base, "restoring");
        String[] now = Files.read(mark, 1 << 16).trim().split("\n");
        if (!now[0].equals(id)) {
            if (!first && !now[0].isEmpty()) throw new Files.Problem("These parts belong to different backups: " + now[0] + " and " + id + ". Choose only the parts of one.");
            base.mkdirs();
            room.need(all);
            try (FileWriter w = new FileWriter(new File(base, "unfinished"))) { w.write("1"); }
            try (FileWriter w = new FileWriter(mark)) { w.write(id + "\n" + of + "\n"); }
        }
        if (!missing(mark).contains(part)) return missing(mark).isEmpty();  // it is here already
        CRC32 c = new CRC32();
        byte[] b = new byte[1 << 20];
        long at = start, end = start + length;
        String what = "Restoring part " + part + " of " + of;
        for (Entry e : list) {
            if (e.size == 0) { e.from.getParentFile().mkdirs(); new FileOutputStream(e.from).close(); }
            if (e.start + e.size <= at || e.start >= end) continue;
            e.from.getParentFile().mkdirs();
            try (RandomAccessFile f = new RandomAccessFile(e.from, "rw")) {
                if (f.length() > e.size) f.setLength(e.size);
                f.seek(at - e.start);
                for (long stop = Math.min(end, e.start + e.size); at < stop; ) {
                    int k = in.read(b, 0, (int) Math.min(b.length, stop - at));
                    if (k < 0) throw new IOException("part " + part + " ended too early. Check the connection and choose it again");
                    f.write(b, 0, k);
                    c.update(b, 0, k);
                    at += k;
                    p.at(what, at - start, length);
                }
            }
        }
        if (at != end || c.getValue() != sum) throw new Files.Problem("Part " + part + " is damaged. Choose it again.");
        try (FileWriter w = new FileWriter(mark, true)) { w.write(part + "\n"); }
        return missing(mark).isEmpty();
    }
}

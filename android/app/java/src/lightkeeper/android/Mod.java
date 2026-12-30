package lightkeeper.android;

import java.io.*;
import java.security.cert.Certificate;
import java.util.*;
import java.util.jar.*;
import org.json.*;

/**
 * The mod menu or the custom emotes, which the player adds himself: two files, each with its part of the server (tools/split_menu.py). They are unpacked into
 * srv/menu and srv/emotemod, and phone.py takes them from there. They are programs, so they have to be signed with the key of this app: nobody else's file
 * is ever run.
 */
final class Mod {
    static final class Wrong extends Exception { Wrong(String s) { super(s); } }
    private static final long MOST = 32 << 20;
    private final Files files;
    /** What it says it is, its folder in srv, and the file that has to be in it. */
    static final String[][] ALL = { { "menu", "menu", "mods.py" }, { "emotes", "emotemod", "emotes.py" } };
    /** The lowest and the highest number of a mod that goes with this app, as in server/addmenu.py (docs/mods.md). */
    private static final int[][] FITS = { { 1, 1 }, { 1, 1 } };
    private final int[] fits;
    private final String first;
    private final File dir;
    Mod(Files f, String[] which) { files = f; dir = new File(f.srv, which[1]); first = which[2]; fits = FITS[Arrays.asList(ALL).indexOf(which)]; }
    static Mod of(Files f, String id) {
        for (String[] one : ALL) if (one[0].equals(id)) return new Mod(f, one);
        return null;
    }

    /** What it says about itself, or null if there is none. */
    JSONObject there() {
        if (!new File(dir, first).exists()) return null;
        try { return new JSONObject(Files.read(new File(dir, "mod.json"), 1 << 16)); } catch (JSONException e) { return null; }
    }
    /** -1: it is too old for this app; 1: too new; 0: right. Until v2.1 a mod had no such number. */
    private int age(JSONObject it) { int n = it.optInt("api", 0); return n < fits[0] ? -1 : n > fits[1] ? 1 : 0; }
    /** After an update of the app: a mod that does not go with its server. True: it had to go. */
    boolean old() {
        JSONObject it = there();
        if (it == null && !dir.exists() || it != null && age(it) == 0) return false;
        Files.delete(dir);
        return true;
    }
    void remove() { Files.delete(dir); }

    /** Looks at the whole file first. Only if all of it is right does it take the place of what is there. */
    static JSONObject add(Files files, InputStream from) throws IOException, Wrong {
        File file = new File(files.context.getCacheDir(), "mod.zip"), fresh = new File(files.srv, "mod.new");
        Files.delete(fresh);
        try {
            try (OutputStream o = new FileOutputStream(file)) {
                byte[] b = new byte[1 << 16];
                long all = 0;
                for (int n; (n = from.read(b)) > 0; ) { if ((all += n) > MOST) throw new Wrong("That file is not a mod for Lightkeeper."); o.write(b, 0, n); }
            }
            unpack(files, file, fresh);
            JSONObject it;
            try { it = new JSONObject(Files.read(new File(fresh, "mod.json"), 1 << 16)); } catch (JSONException e) { throw new Wrong("That file is not a mod for Lightkeeper."); }
            Mod mod = of(files, it.optString("lightkeeper"));
            if (mod == null || !new File(fresh, mod.first).exists()) throw new Wrong("That file is not a mod for Lightkeeper.");
            if (mod.age(it) < 0) throw new Wrong("This mod is too old for this Lightkeeper. Download the newest one.");
            if (mod.age(it) > 0) throw new Wrong("This mod is too new for this Lightkeeper. Update Lightkeeper.");
            Files.delete(mod.dir);
            if (!fresh.renameTo(mod.dir)) throw new IOException(mod.dir.getName());
            return it;
        } finally { file.delete(); Files.delete(fresh); }
    }
    private static void unpack(Files files, File file, File to) throws IOException, Wrong {
        byte[] mine;
        try {
            mine = files.context.getPackageManager().getPackageInfo(files.context.getPackageName(), android.content.pm.PackageManager.GET_SIGNATURES).signatures[0].toByteArray();
        } catch (Exception e) { throw new IOException("signature: " + e); }
        try (JarFile z = new JarFile(file, true)) {
            long[] done = { 0 };
            for (Enumeration<JarEntry> l = z.entries(); l.hasMoreElements(); ) {
                JarEntry e = l.nextElement();
                String n = e.getName();
                if (e.isDirectory() || n.startsWith("META-INF/")) continue;
                if (!n.matches("(client/)?[a-z_]+\\.(py|json)")) throw new Wrong("That file is not a mod for Lightkeeper.");
                try (InputStream in = z.getInputStream(e)) { Files.copy(new Most(in, done), new File(to, n), -1, "", new long[1], 0, null); }
                Certificate[] c = e.getCertificates();  // known once all of it has been read
                boolean ours = false;
                try { ours = c != null && c.length > 0 && Arrays.equals(c[0].getEncoded(), mine); } catch (java.security.cert.CertificateException x) { /* not ours */ }
                if (!ours) throw new Wrong("This mod was not made by whoever made this app, so it is not added. Take the one from the same place as the app.");
            }
        } catch (java.util.zip.ZipException e) { throw new Wrong("That file is not a mod for Lightkeeper."); }
        catch (SecurityException e) { throw new Wrong("That file is damaged or was changed. Download it again."); }
    }
    /** A small file can unpack to a very large one. */
    private static final class Most extends FilterInputStream {
        private final long[] done;
        Most(InputStream in, long[] d) { super(in); done = d; }
        @Override public int read(byte[] b, int at, int n) throws IOException {
            int r = super.read(b, at, n);
            if (r > 0 && (done[0] += r) > MOST) throw new java.util.zip.ZipException("too large");
            return r;
        }
        @Override public int read(byte[] b) throws IOException { return read(b, 0, b.length); }
    }
}

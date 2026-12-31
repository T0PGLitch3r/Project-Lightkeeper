package lightkeeper.android;

import java.io.*;
import java.nio.*;
import java.util.*;

/**
 * The player's own emotes, which he adds on the page Mods: packs (.bin, those that begin with VEP1) and movements (.bvh). They are only data, so nobody has to
 * sign them. They go into the folder that the custom emotes read (server/emotes.py), which finds new ones by itself, also while the game runs.
 */
final class Emotes {
    private static final long MOST = 256 << 20;  // as in server/emotes.py
    static File folder() { return new File(Files.visible(), "emotes"); }
    static List<File> all() {
        List<File> l = new ArrayList<>();
        File[] in = folder().listFiles();
        if (in != null) for (File f : in) if (f.isFile() && f.getName().toLowerCase(Locale.US).matches("[^|\n]*\\.(bin|bvh)")) l.add(f);
        Collections.sort(l);
        return l;
    }
    static String size(File f) { return f.length() < 1 << 20 ? Math.max(1, f.length() >> 10) + " KB" : (f.length() >> 20) + " MB"; }

    /** By its first bytes: ".bin", ".bvh", or null if it is neither. The stream is where it was. */
    static String kind(BufferedInputStream in) throws IOException {
        byte[] b = new byte[64];
        int n = 0;
        in.mark(b.length);
        for (int k; n < b.length && (k = in.read(b, n, b.length - n)) > 0; ) n += k;
        in.reset();
        String s = new String(b, 0, n, "ISO-8859-1");
        return s.startsWith("VEP1") ? ".bin" : s.replaceFirst("^(\u00ef\u00bb\u00bf)?\\s*", "").toUpperCase(Locale.US).startsWith("HIERARCHY") ? ".bvh" : null;
    }
    /** What to say. The file only takes its place when all of it is here and right. The name counts: an emote that is equipped is known by it. */
    static String add(InputStream from, String name, long size, Files.Progress p) throws IOException, Mod.Wrong {
        BufferedInputStream in = new BufferedInputStream(from, 1 << 16);
        String kind = kind(in);
        if (kind == null) throw new Mod.Wrong((name.isEmpty() ? "That file" : name) + " holds no emotes that Lightkeeper can read. It takes .bin packs that begin with VEP1, and .bvh files.");
        if (size > MOST) throw new Mod.Wrong(name + " is too big. An emote file can have up to 256 MB.");
        name = name.replaceAll("[/\\\\|:*?\"<>\\p{Cntrl}]", "_").replaceFirst("^\\.+", "");
        if (!name.toLowerCase(Locale.US).endsWith(kind)) name = (name.isEmpty() ? "emotes" : name) + kind;
        File to = new File(folder(), name), fresh = new File(folder(), name + ".new");
        folder().mkdirs();
        if (!folder().isDirectory()) throw new IOException("the folder Lightkeeper/emotes cannot be made. Allow Lightkeeper to use all files in Android's settings");
        try {
            Files.copy(in, fresh, -1, "Copying " + name, new long[1], size, p);
            if (fresh.length() > MOST) throw new Mod.Wrong(name + " is too big. An emote file can have up to 256 MB.");
            int n = kind.equals(".bin") ? count(fresh, name) : 1;
            for (File f : all()) if (!f.equals(to) && same(f, fresh)) return "You have these emotes already, as " + f.getName() + ".";
            boolean old = to.exists();
            to.delete();
            if (!fresh.renameTo(to)) throw new IOException(name + " cannot be written");
            return name + (old ? " replaced: " : " added: ") + (n == 1 ? "1 emote." : n + " emotes.");
        } finally { fresh.delete(); new File(fresh.getPath() + ".part").delete(); }
    }
    /** How many emotes are in a pack; the file is described in server/emotes_pack.py. */
    private static int count(File f, String name) throws IOException, Mod.Wrong {
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
            long size = r.length();
            byte[] b = new byte[16];
            if (size < 16) throw new Mod.Wrong(name + " is not complete. Download it again.");
            r.readFully(b);
            ByteBuffer h = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
            int version = h.getInt(4), many = h.getInt(12);
            if (version != 1 || many < 1 || many >= 5000) throw new Mod.Wrong(name + " is another kind of pack, which Lightkeeper cannot read.");
            if ((h.getInt(8) & 0xffffffffL) != size || 16 + 128L * many > size) throw new Mod.Wrong(name + " is not complete. Download it again.");
            byte[] table = new byte[128 * many];
            r.readFully(table);
            ByteBuffer t = ByteBuffer.wrap(table).order(ByteOrder.LITTLE_ENDIAN);
            int good = 0;
            for (int i = 0; i < many; i++) {
                long at = t.getInt(128 * i + 88) & 0xffffffffL, much = t.getInt(128 * i + 92) & 0xffffffffL;
                if (much < 32 || at + much > size) continue;
                r.seek(at);
                if (r.readInt() == 0x5649414e /* VIAN */) good++;
            }
            if (good == 0) throw new Mod.Wrong(name + " has no emotes in it that Lightkeeper can read.");
            return good;
        }
    }
    private static boolean same(File a, File b) throws IOException {
        if (a.length() != b.length()) return false;
        try (DataInputStream x = new DataInputStream(new FileInputStream(a)); DataInputStream y = new DataInputStream(new FileInputStream(b))) {
            byte[] p = new byte[1 << 16], q = new byte[1 << 16];
            for (long left = a.length(); left > 0; ) {
                int n = (int) Math.min(left, p.length);
                x.readFully(p, 0, n);
                y.readFully(q, 0, n);
                if (!Arrays.equals(p, q)) return false;
                left -= n;
            }
            return true;
        }
    }
}

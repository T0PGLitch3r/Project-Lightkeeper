package lightkeeper.android;

import android.content.*;
import android.net.Uri;

/** Where backups go: chosen on the page Settings (Pages.java). Lightkeeper signs in nowhere; it is always the other app that uploads, to the player's own account. */
final class Cloud {
    /** How an app takes files: it is a place in Android's own file chooser, or only something one can share with. */
    private static final int PLACE = 0, SHARE = 1;
    private static final long GB = 1L << 30;
    static final Cloud[] ALL = {
        new Cloud("drive", "Google Drive", "com.google.android.apps.docs", PLACE, 4 * GB, "A free account has 15 GB in all, together with Gmail and Google Photos. What you have deleted there still counts until you empty its bin."),
        new Cloud("mega", "MEGA", "mega.privacy.android.app", PLACE, 4 * GB, "A free account has about 20 GB. Open MEGA afterwards and leave it open until its uploads are done."),
        new Cloud("mediafire", "MediaFire", "com.mediafire.android", SHARE, GB, "A free account has about 10 GB, and takes only files of a limited size: so the parts are smaller."),
        new Cloud("onedrive", "OneDrive", "com.microsoft.skydrive", PLACE, 4 * GB, "A free account has 5 GB."),
        new Cloud("dropbox", "Dropbox", "com.dropbox.android", PLACE, 4 * GB, "A free account has 2 GB."),
        new Cloud("phone", "This phone, SD card or USB", null, PLACE, 4 * GB - (64 << 20), "A backup on this phone is gone with the phone: a card, a USB stick or a computer is better."),  // FAT32 has no larger files
        new Cloud("place", "Another app, in the file chooser", null, PLACE, 4 * GB, "The app has to be in the menu of Android's file chooser."),
        new Cloud("share", "Another app, by sharing", null, SHARE, GB, "The app has to be able to upload what is shared with it.") };
    final String id, name, app, note;
    final long most;  // the size of a part
    private final int way;
    private Cloud(String id, String name, String app, int way, long most, String note) { this.id = id; this.name = name; this.app = app; this.way = way; this.most = most; this.note = note; }

    static SharedPreferences saved(Context c) { return c.getSharedPreferences("backup", Context.MODE_PRIVATE); }
    static Cloud now(Context c) { return of(saved(c).getString("cloud", "drive")); }
    static Cloud of(String id) {
        for (Cloud x : ALL) if (x.id.equals(id)) return x;
        return ALL[0];
    }
    void choose(Context c) { saved(c).edit().putString("cloud", id).apply(); }
    boolean shares() { return way == SHARE; }
    boolean there(Context c) {
        if (app == null) return true;
        try { return c.getPackageManager().getApplicationInfo(app, 0).enabled; } catch (android.content.pm.PackageManager.NameNotFoundException e) { return false; }
    }
    /** In a sentence. */
    String called() { return app == null ? "the other app" : name; }
    String button() { return app == null ? id.equals("phone") ? "Back up to this phone, card or USB" : "Back up the game" : "Back up to " + name; }
    /** Which backup in which place: what is written to one is not in the others. */
    String key(Backup b) { return id.equals("drive") ? b.id : b.id + " " + id; }
    /** Only from Drive and the phone's own storage it is known that a place can still be asked for later. */
    boolean asks() { return id.equals("drive") || id.equals("phone"); }
    /** Where the file chooser opens: where the last backup went, or the app itself if that is known. It may ignore it. */
    Uri start(Context c) {
        String last = saved(c).getString("place " + id, null);
        if (last != null) return Uri.parse(last);
        if (id.equals("mega")) return android.provider.DocumentsContract.buildDocumentUri("mega.privacy.android.app.cloud.documents", "mega_cloud_drive_root");
        if (id.equals("phone")) return android.provider.DocumentsContract.buildDocumentUri("com.android.externalstorage.documents", "primary:Download");
        return null;
    }
}

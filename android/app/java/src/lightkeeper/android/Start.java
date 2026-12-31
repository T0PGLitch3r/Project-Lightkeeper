package lightkeeper.android;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.*;
import android.net.Uri;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.net.*;

/** The first screen. Play gets the files ready, starts the server and then the game; Mods and Settings are what is on in it (Pages.java). */
public final class Start extends Activity {
    static final int BACK = 0xFF0B1220;
    private static final int CARD = 0xFF141E30, TEXT = 0xFFE8EEF7, SOFT = 0xFF9FB0C8, GOLD = 0xFFE9C46A;
    private TextView title, text;
    private ProgressBar bar;
    private static final int MOD = 3, FOLDER = 4, APP = 5;
    private Button main, real, other, log;
    private Files files;
    private View[] pages;
    private Pages mods, graphics;
    private TabsView tabs;
    private boolean busy, bound, ready, taking;
    private Files.Missing missing;  // what the player has to add
    private String again;
    private final ServiceConnection server = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName n, IBinder b) { }
        @Override public void onServiceDisconnected(ComponentName n) { }
    };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        files = new Files(this);
        getWindow().setStatusBarColor(BACK);
        getWindow().setNavigationBarColor(BACK);
        LinearLayout l = new LinearLayout(this);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        l.setPadding(dp(24), dp(24), dp(24), dp(24));
        l.setBackgroundColor(BACK);
        ImageView i = new ImageView(this);
        i.setImageResource(getResources().getIdentifier("tile", "drawable", getPackageName()));
        l.addView(i, new LinearLayout.LayoutParams(dp(176), dp(176)));
        title = say(l, 22, TEXT, true);
        text = say(l, 15, SOFT, false);
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        bar.setProgressTintList(android.content.res.ColorStateList.valueOf(GOLD));
        l.addView(bar, with(dp(16), wide()));
        main = button(l, GOLD, BACK);
        main.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { next(); } });
        real = button(l, CARD, TEXT);
        real.setText("Open Destiny: Rising to download more");
        real.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) {
            Intent i = getPackageManager().getLaunchIntentForPackage(Files.GAME);
            if (i != null) startActivity(i); else tell("Destiny: Rising is not installed on this phone.");
        } });
        other = button(l, CARD, TEXT);
        other.setText("Choose the folder myself");
        other.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { if (missing != null) choose(FOLDER); else automatic(); } });
        log = button(l, CARD, TEXT);
        log.setText("Send the log");
        log.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { share(); } });
        ScrollView s = new ScrollView(this);
        s.setFillViewport(true);
        s.setBackgroundColor(BACK);
        s.addView(l);
        mods = new Pages(this, files, Pages.MODS, new Pages.Adder() { @Override public void mod(String what) {
            if (what.equals(Pages.ADD)) { ask(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*"), MOD); return; }
            final String id = what.substring(Pages.REMOVE.length());
            boolean menu = id.equals("menu");
            new android.app.AlertDialog.Builder(Start.this).setTitle(menu ? "Remove the mod menu?" : "Remove the custom emotes?")
                .setMessage((menu ? "Your save, spots and settings stay." : "Your own files in the folder emotes stay.") + " You can add it again at any time.")
                .setNegativeButton("Cancel", null).setPositiveButton("Remove", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { change(null, id); } }).show();
        } });
        graphics = new Pages(this, files, Pages.GRAPHICS, null);
        pages = new View[] { s, mods.view, graphics.view };
        FrameLayout f = new FrameLayout(this);
        int most = getResources().getDisplayMetrics().widthPixels > dp(600) ? dp(560) : ViewGroup.LayoutParams.MATCH_PARENT;  // a wide screen: not from edge to edge
        for (View v : pages) f.addView(v, new FrameLayout.LayoutParams(v == s ? ViewGroup.LayoutParams.MATCH_PARENT : most, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.CENTER_HORIZONTAL));
        tabs = new TabsView(this, getResources().getDisplayMetrics().density, new TabsView.Turner() { @Override public void turn(int to) { open(to); } });
        LinearLayout all = new LinearLayout(this);
        all.setOrientation(LinearLayout.VERTICAL);
        all.setBackgroundColor(BACK);
        all.setFitsSystemWindows(true);
        all.addView(f, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        all.addView(tabs, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(TabsView.HEIGHT)));
        setContentView(all);
        open(0);
    }
    private void open(int page) {
        for (int i = 0; i < pages.length; i++) pages[i].setVisibility(i == page ? View.VISIBLE : View.GONE);
        tabs.set(page);
        if (page == 1) mods.show(); else if (page == 2) graphics.show();
    }
    @Override public void onBackPressed() { if (tabs.page() > 0) open(0); else super.onBackPressed(); }
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }
    private int wide() { return Math.min(dp(420), getResources().getDisplayMetrics().widthPixels - dp(48)); }
    private LinearLayout.LayoutParams with(int top, int width) { LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(width, ViewGroup.LayoutParams.WRAP_CONTENT); p.topMargin = top; return p; }
    private TextView say(LinearLayout l, int size, int colour, boolean bold) {
        TextView t = new TextView(this);
        t.setTextSize(size);
        t.setTextColor(colour);
        t.setGravity(Gravity.CENTER);
        t.setLineSpacing(0, 1.15f);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        l.addView(t, with(dp(bold ? 16 : 8), wide()));
        return t;
    }
    private Button button(LinearLayout l, int back, int front) {
        Button b = new Button(this);
        GradientDrawable g = new GradientDrawable();
        g.setColor(back);
        g.setCornerRadius(dp(14));
        b.setBackground(new RippleDrawable(android.content.res.ColorStateList.valueOf(0x33FFFFFF), g, null));
        b.setTextColor(front);
        b.setAllCaps(false);
        b.setTextSize(16);
        b.setMinHeight(dp(52));
        l.addView(b, with(dp(16), wide()));
        return b;
    }
    private void show(String t, String s, String button, int progress) {
        title.setText(t);
        text.setText(s);
        main.setVisibility(button == null ? View.GONE : View.VISIBLE);
        if (button != null) main.setText(button);
        bar.setVisibility(progress == -2 ? View.GONE : View.VISIBLE);
        bar.setIndeterminate(progress == -1);
        if (progress >= 0) bar.setProgress(progress);
        other.setVisibility(View.GONE);
        real.setVisibility(View.GONE);
        log.setVisibility(busy ? View.GONE : View.VISIBLE);
    }

    private boolean allowed() {
        try { return (Boolean) Environment.class.getMethod("isExternalStorageManager").invoke(null); } catch (ReflectiveOperationException e) { return true; }
    }
    @Override protected void onResume() {
        super.onResume();
        open(tabs.page());  // back from the game: something may have been changed there
        if (busy) return;
        if (taking) {  // back from the first start (Setup.java)
            taking = false;
            unbind();
            String said = files.taken();
            again = said.equals("done") ? "Everything is set up. You can play now." : said.startsWith("failed") ? "Setting up did not work: " + said.substring(6).trim() + ".\nYou can try it again. If it goes on like that, please send the log."
                : "Setting up was not finished. Please try it again, and keep the app open.";
        }
        if (files.learn()) again = "The game took this phone for an emulator and stopped. Lightkeeper has made a note of it: press Play once more.";
        if (!allowed()) { show("Lightkeeper", "Lightkeeper runs your own copy of the game. To read its files on this phone, the app needs \"All files access\".", "Allow access", -2); return; }
        prepare();
    }
    private void next() {
        if (!allowed()) {
            try { startActivity(new Intent("android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION", Uri.parse("package:" + getPackageName()))); }
            catch (ActivityNotFoundException e) { startActivity(new Intent("android.settings.MANAGE_ALL_FILES_ACCESS_PERMISSION")); }
            return;
        }
        if (ready) play(); else if (missing != null) { if (missing.app) choose(APP); else automatic(); } else prepare();
    }

    private void prepare() {
        if (busy) return;
        busy = true;
        ready = false;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        show("Checking the files", "One moment", null, -1);
        new Thread() { @Override public void run() {
            String problem = null;
            missing = null;
            for (int i = 0; i < 40 && !bound && answers(); i++) SystemClock.sleep(250);  // the server of the first start is about to end
            try {
                files.prepare(progress());
            } catch (Files.Missing e) { missing = e; problem = e.getMessage(); }
            catch (Files.Problem e) { problem = e.getMessage(); }
            catch (Exception e) { problem = "Something went wrong while the files were being prepared:\n" + e; }
            if (problem == null && files.untaken()) done(null, "One more step", "The game now starts once by itself, to make the offline server's files from it. That takes a few minutes and closes by itself. Keep the app open, and the phone charged.");
            else done(problem, "Ready to play", "The first start takes longer: the server makes its keys, and the game its shaders.");
        } }.start();
    }
    private Files.Progress progress() {
        final long[] last = { 0 };
        return new Files.Progress() { @Override public void at(final String what, final long done, final long all) {
            if (System.currentTimeMillis() - last[0] < 100) return;
            last[0] = System.currentTimeMillis();
            runOnUiThread(new Runnable() { @Override public void run() { if (busy) show("Getting ready", what + ". This happens once.", null, all > 0 ? (int) (done * 1000 / all) : -1); } });
        } };
    }

    // ---- the game's own files, from this phone ----
    private void look(String at) {
        try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(at))); } catch (ActivityNotFoundException e) { tell("Open this page: " + at); }
    }
    /** Out of Android/data, where only Shizuku can read (Helper.java). */
    private void automatic() {
        if (busy) return;
        int state = Helper.state(this);
        if (state == Helper.READY) { how(); return; }
        if (state == Helper.ASKS) {
            try {
                Helper.ask(new Helper.Answer() { @Override public void allowed(final boolean yes) { runOnUiThread(new Runnable() { @Override public void run() {
                    if (isFinishing()) return;
                    if (yes) how(); else tell("Lightkeeper may not use Shizuku yet. Open Shizuku, tap \"Authorized applications\", and switch Lightkeeper on.");
                } }); } });
            } catch (IOException e) { tell(e.getMessage()); }
            return;
        }
        final boolean there = state == Helper.STOPPED;
        new android.app.AlertDialog.Builder(this).setTitle(there ? "Start Shizuku first" : "One free app is needed")
            .setMessage((there ? "" : "Android locks the game's folder for every app. The free app Shizuku can open it, without a PC and without root.\n\n1. Install Shizuku.\n\n") +
                (there ? "1. " : "2. ") + "Switch on Wi-Fi. In the phone's settings, switch on the developer options (tap the build number 7 times), and in them Wireless debugging.\n\n" +
                (there ? "2. " : "3. ") + "In Shizuku, tap Pairing. In Wireless debugging, tap \"Pair device with pairing code\", and type that code into Shizuku's notification.\n\n" +
                (there ? "3. " : "4. ") + "In Shizuku, tap Start. Then come back here and press the button again.\n\nIt is only needed this once. You can switch Wireless debugging off afterwards.")
            .setNegativeButton("Cancel", null).setNeutralButton("Choose the folder myself", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { choose(FOLDER); } })
            .setPositiveButton(there ? "Open Shizuku" : "Get Shizuku", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) {
                Intent i = there ? getPackageManager().getLaunchIntentForPackage(Helper.APP) : null;
                if (i != null) startActivity(i); else look("https://shizuku.rikka.app/download/");
            } }).show();
    }
    private void how() {
        if (files.onlyObb()) { fetch(false); return; }  // nothing to choose: it is copied
        new android.app.AlertDialog.Builder(this).setTitle("Get the game's files").setMessage("They are kept in Android/obb/lightkeeper.android. Android deletes them there when you remove Lightkeeper.\n\nCopy: the game itself stays as it is. It needs as much space again as the game's files, about 20 GB.\n\n" +
                "Move: needs only about 3 GB, but the files are deleted from the game itself. To play it online again, it has to download them again.")
            .setNeutralButton("Cancel", null)
            .setNegativeButton("Move", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { fetch(true); } })
            .setPositiveButton("Copy", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { fetch(false); } }).show();
    }
    private void fetch(final boolean move) {
        work(new Work() { @Override public void run() throws IOException, Files.Problem { files.fetch(new Helper(), move, progress()); } });
    }
    private void choose(int what) {
        if (busy) return;
        try {
            if (what == APP) startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE), APP);
            else startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), FOLDER);
        } catch (ActivityNotFoundException e) { tell("This phone has no app to choose files with. Put them into a folder Lightkeeper next to Download yourself."); }
    }
    /** The place of a folder that was chosen, or null if it is not on this phone or its card. */
    private static File place(Uri tree) {
        if (!"com.android.externalstorage.documents".equals(tree.getAuthority())) return null;
        String id = android.provider.DocumentsContract.getTreeDocumentId(tree);
        int i = id.indexOf(':');
        if (i < 0) return null;
        File root = id.startsWith("primary:") ? Environment.getExternalStorageDirectory() : id.startsWith("home:") ? new File(Environment.getExternalStorageDirectory(), "Documents") : new File("/storage/" + id.substring(0, i));
        return new File(root, id.substring(i + 1));
    }
    private void folder(Uri tree) {
        final File from = place(tree), game = from == null ? null : Files.find(from);
        if (from == null) { tell("Please choose a folder that is on this phone."); return; }
        try {
            if (game == null && files.addObb(from, null)) { work(new Work() { @Override public void run() throws IOException, Files.Problem { files.addObb(from, progress()); } }); return; }
        } catch (IOException | Files.Problem e) { tell(e.getMessage()); return; }
        if (game == null) { tell("There are no files of the game in " + from.getName() + ". Choose the folder " + Files.GAME + ", with everything that is in it (files/LocalData/Patch)."); return; }
        if (game.equals(files.game) || game.getPath().startsWith(files.base.getPath() + "/")) { prepare(); return; }
        android.app.AlertDialog.Builder b = new android.app.AlertDialog.Builder(this).setTitle("Add the game's files?").setMessage("They are kept in Android/obb/lightkeeper.android. Android deletes them there when you remove Lightkeeper.\n\nMove: needs hardly any more space. The folder is then no longer where it was.\n\nCopy: needs as much space again, up to 20 GB.")
            .setNeutralButton("Cancel", null).setNegativeButton("Copy", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { add(game, false, null); } });
        if (game.getPath().startsWith(Environment.getExternalStorageDirectory().getPath())) b.setPositiveButton("Move", new DialogInterface.OnClickListener() { @Override public void onClick(DialogInterface d, int w) { add(game, true, null); } });
        b.show();
    }
    private void add(final File game, final boolean move, final Uri app) {
        work(new Work() { @Override public void run() throws IOException, Files.Problem {
            if (app == null) { files.add(game, move, progress()); return; }
            long size = 0;
            try (android.content.res.AssetFileDescriptor f = getContentResolver().openAssetFileDescriptor(app, "r")) { if (f != null) size = Math.max(0, f.getLength()); } catch (IOException e) { /* then without a percentage */ }
            try (InputStream in = getContentResolver().openInputStream(app)) { if (in == null) throw new IOException("no file"); files.add(in, size, progress()); }
        } });
    }
    private interface Work { void run() throws IOException, Files.Problem; }
    private void work(final Work what) {
        if (busy) return;
        busy = true;
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        show("Getting ready", "One moment", null, -1);
        new Thread() { @Override public void run() {
            String problem = null;
            try { what.run(); }
            catch (Files.Problem e) { problem = e.getMessage(); }
            catch (IOException | RuntimeException e) { problem = "That did not work: " + e.getMessage(); }
            final String p = problem;
            runOnUiThread(new Runnable() { @Override public void run() { busy = false; prepare(); if (p != null && !isFinishing()) tell(p); } });
        } }.start();
    }
    private void done(final String problem, final String t, final String s) {
        runOnUiThread(new Runnable() { @Override public void run() {
            busy = false;
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            ready = problem == null;
            boolean first = ready && files.untaken();
            show(ready ? t : missing != null ? "Add your game" : "Not ready yet", !ready ? problem : again != null ? again : s, first ? "Set up" : ready ? "Play" : missing == null ? "Check again" : missing.app ? "Choose the game's APK" : "Get the files automatically", -2);
            String[] part = ready && !first ? files.partial().split(" ") : new String[0];
            if (part.length == 2) {
                text.append("\n\nYour game has only downloaded a part of itself so far (" + part[0] + " of " + part[1] + " level files), so many places are missing. Lightkeeper is offline and cannot download them.\n\n1. Open the real " +
                    "Destiny: Rising app and download everything in its Download Center (the arrow at the top left).\n2. Come back and press \"Update the game's files\".");
                real.setVisibility(View.VISIBLE);
            }
            again = null;
            boolean update = ready && files.own();
            other.setText(update ? "Update the game's files" : "Choose the folder myself");
            if (update || missing != null && !missing.app) other.setVisibility(View.VISIBLE);
        } });
    }

    private static boolean answers() {
        try (Socket s = new Socket()) { s.connect(new InetSocketAddress("127.0.0.1", Server.PORT), 300); return true; } catch (IOException e) { return false; }
    }
    private void play() {
        if (busy) return;
        busy = true;
        show("Starting the server", "It runs on this phone only. Nothing goes to the internet.", null, -1);
        final boolean first = files.untaken();
        try { files.take(first); } catch (IOException e) { done("The phone's storage cannot be written: " + e, "", ""); return; }
        final File out = new File(files.srv, "runtime/server.out.txt");
        if (!bound) { out.delete(); bound = bindService(new Intent(this, Server.class), server, BIND_AUTO_CREATE | BIND_IMPORTANT); }
        new Thread() { @Override public void run() {
            String problem = "The server did not start within two minutes. Please send the log.";
            for (int i = 0; i < 240; i++) {
                if (answers()) { problem = null; break; }
                if (Files.read(out, 4000).contains("the server has ended")) { problem = "The server could not start. Please send the log."; break; }
                SystemClock.sleep(500);
            }
            if (problem == null) try {
                File ca = new File(files.srv, "runtime/server_pki/ca.crt");
                try (InputStream in = new FileInputStream(ca)) { Files.copy(in, new File(files.state, "server_pki/ca.crt"), -1, "", new long[1], 0, null); }
            } catch (IOException e) { problem = "The server's certificate is not there: " + e; }
            final String p = problem;
            runOnUiThread(new Runnable() { @Override public void run() {
                if (p == null) { taking = first; startActivity(new Intent(Start.this, Game.class)); busy = false; }
                else { unbind(); done(p, "", ""); }
            } });
        } }.start();
    }

    // ---- the mods that are files of their own ----
    private void tell(String what) { new android.app.AlertDialog.Builder(this).setMessage(what).setPositiveButton("OK", null).show(); }
    private void ask(Intent i, int what) {
        try { startActivityForResult(i.addCategory(Intent.CATEGORY_OPENABLE), what); }
        catch (ActivityNotFoundException e) { tell("This phone has no app to choose files with."); }
    }
    @Override protected void onActivityResult(int what, int result, Intent data) {
        if (what == FOLDER && result == RESULT_OK && data != null && data.getData() != null) folder(data.getData());
        if (what == APP && result == RESULT_OK && data != null && data.getData() != null) add(null, false, data.getData());
        if (what == MOD && result == RESULT_OK && data != null && data.getData() != null) change(data.getData(), null);
    }
    /** Adds the one at this place; null: takes away the one with this id. */
    private void change(final Uri from, final String id) {
        if (busy) { tell("Lightkeeper is still getting ready. Try again in a moment."); return; }
        busy = true;
        unbind();  // a server that runs goes on with what it has
        final boolean was = ready;
        show(from == null ? "Removing the mod" : "Adding the mod", "One moment", null, -1);
        new Thread() { @Override public void run() {
            String said;
            for (int i = 0; i < 40 && answers(); i++) SystemClock.sleep(250);
            if (answers()) said = "The game is still running. Close it, then try again. Nothing was changed.";
            else try {
                if (from == null) { Mod.of(files, id).remove(); said = (id.equals("menu") ? "The mod menu is gone. " : "The custom emotes are gone. ") + "The game runs without it from the next start."; }
                else try (InputStream in = getContentResolver().openInputStream(from)) {
                    if (in == null) throw new IOException("no file");
                    org.json.JSONObject it = Mod.add(files, in);
                    said = it.optString("name", "The mod") + " added. " + (it.optString("lightkeeper").equals("menu") ? "Press Play: the gold star in the game opens it."
                        : "Press Play. In the game, open Appearance, the emotes, and there Custom.");
                }
            } catch (Mod.Wrong e) { said = e.getMessage() + "\n\nNothing was changed."; }
            catch (IOException | RuntimeException e) { said = "The file could not be read: " + e.getMessage(); }
            final String s = said;
            runOnUiThread(new Runnable() { @Override public void run() {
                if (isFinishing() || isDestroyed()) return;
                busy = false;
                if (was) done(null, "Ready to play", "Press Play to go on."); else prepare();
                mods.show();
                tell(s);
            } });
        } }.start();
    }
    private void unbind() { if (bound) { unbindService(server); bound = false; } }
    @Override protected void onDestroy() { unbind(); super.onDestroy(); }

    private void share() {
        try { files.logs(); } catch (IOException e) { Toast.makeText(this, "The log could not be written: " + e, Toast.LENGTH_LONG).show(); return; }
        Intent i = new Intent(Intent.ACTION_SEND).setType("application/zip").putExtra(Intent.EXTRA_STREAM, Logs.URI).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri("log", Logs.URI));
        startActivity(Intent.createChooser(i, "Send the log"));
    }
}

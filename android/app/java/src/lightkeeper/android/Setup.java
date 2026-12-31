package lightkeeper.android;

import android.app.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.view.*;
import android.widget.*;

/**
 * The first start without a PC: the game runs once to make the server's files (app/server/take.py). This says how far it is, over the game's first
 * screen, touches that screen where it says "Tap anywhere to start", and closes the game at the end.
 */
final class Setup {
    private final Activity game;
    private final Files files;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final long begun = SystemClock.uptimeMillis();
    private LinearLayout panel;
    private TextView title, text;
    private ProgressBar bar;
    private volatile boolean tapping = true;
    private volatile boolean refused;  // this Android does not let the app touch its own screen
    private boolean over;
    private final Runnable look = new Runnable() { @Override public void run() { look(); } };

    Setup(Activity a, Files f) { game = a; files = f; }
    void run() {
        main.post(look);
        new Thread("taps") { @Override public void run() {
            Instrumentation hand = new Instrumentation();
            SystemClock.sleep(15000);
            while (tapping) {
                View all = game.getWindow().getDecorView();
                float x = all.getWidth() / 2f, y = all.getHeight() * .56f;
                try {
                    long t = SystemClock.uptimeMillis();
                    hand.sendPointerSync(MotionEvent.obtain(t, t, MotionEvent.ACTION_DOWN, x, y, 0));
                    SystemClock.sleep(80);
                    hand.sendPointerSync(MotionEvent.obtain(t, SystemClock.uptimeMillis(), MotionEvent.ACTION_UP, x, y, 0));
                } catch (SecurityException e) { refused = true; return; }
                catch (RuntimeException e) { Files.note(new java.io.File(files.state, "overlay.txt"), "tap: " + e); }  // the player does it then
                SystemClock.sleep(6000);
            }
        } }.start();
    }
    private int dp(int n) { return Math.round(n * game.getResources().getDisplayMetrics().density); }
    private TextView say(int size, int colour) {
        TextView t = new TextView(game);
        t.setTextSize(size);
        t.setTextColor(colour);
        t.setGravity(Gravity.CENTER);
        panel.addView(t);
        return t;
    }
    private void show() {
        IBinder window = game.getWindow().getDecorView().getWindowToken();
        if (panel != null || window == null) return;
        panel = new LinearLayout(game);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(20), dp(12), dp(20), dp(14));
        GradientDrawable g = new GradientDrawable();
        g.setColor(0xF20B1220);
        g.setCornerRadius(dp(14));
        panel.setBackground(g);
        title = say(17, 0xFFE8EEF7);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        text = say(14, 0xFF9FB0C8);
        bar = new ProgressBar(game, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(100);
        bar.setProgressTintList(android.content.res.ColorStateList.valueOf(0xFFE9C46A));
        panel.addView(bar, new LinearLayout.LayoutParams(dp(380), ViewGroup.LayoutParams.WRAP_CONTENT));
        WindowManager.LayoutParams p = new WindowManager.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.TYPE_APPLICATION_PANEL,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE | WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED, PixelFormat.TRANSLUCENT);
        p.gravity = Gravity.TOP | Gravity.CENTER_HORIZONTAL;
        p.y = dp(16);
        p.token = window;
        try { game.getWindowManager().addView(panel, p); } catch (RuntimeException e) { panel = null; }
    }
    private void look() {
        if (over || game.isFinishing()) return;
        String now = files.taken();
        if (now.equals("done") || now.startsWith("failed")) { end(); return; }
        show();
        String[] part = now.split(" ", 3);
        int step = 1, percent = 0;
        try { step = Integer.parseInt(part[0]); percent = Integer.parseInt(part[1]); } catch (RuntimeException e) { /* it has said nothing yet */ }
        if (step > 1) tapping = false;
        if (panel != null) {
            title.setText("Setting up: step " + Math.min(step, 4) + " of 4");
            text.setText((part.length > 2 ? part[2] : "Starting the game") + ". This happens once. Keep the app open." +
                         (step == 1 && (refused || SystemClock.uptimeMillis() - begun > 60000) ? "\nWhen the game says \"Tap anywhere to start\", tap the screen." : ""));
            bar.setIndeterminate(step == 1);
            bar.setProgress(percent);
        }
        main.postDelayed(look, 500);
    }
    private void end() {
        close();
        game.finish();
        main.postDelayed(new Runnable() { @Override public void run() { android.os.Process.killProcess(android.os.Process.myPid()); } }, 400);  // the game keeps much of the memory otherwise
    }
    void close() {
        over = true;
        tapping = false;
        if (panel != null) try { game.getWindowManager().removeViewImmediate(panel); } catch (RuntimeException e) { /* gone with the game's window */ }
        panel = null;
    }
}

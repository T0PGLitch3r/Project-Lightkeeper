package android.os;

/** Android 8's class, for the compiler only: the android.jar that the app is built with is older. It is not put into the app. */
public abstract class ProxyFileDescriptorCallback {
    public long onGetSize() throws android.system.ErrnoException { return 0; }
    public int onRead(long offset, int size, byte[] data) throws android.system.ErrnoException { return 0; }
    public abstract void onRelease();
}

package moe.shizuku.api;

import android.os.*;

/** What Shizuku hands itself over in. Its name and contents have to be these (Shizuku-API, MIT licence: licences/Shizuku-API.txt). */
public class BinderContainer implements Parcelable {
    public final IBinder binder;
    BinderContainer(Parcel in) { binder = in.readStrongBinder(); }
    @Override public int describeContents() { return 0; }
    @Override public void writeToParcel(Parcel to, int flags) { to.writeStrongBinder(binder); }
    public static final Creator<BinderContainer> CREATOR = new Creator<BinderContainer>() {
        @Override public BinderContainer createFromParcel(Parcel in) { return new BinderContainer(in); }
        @Override public BinderContainer[] newArray(int n) { return new BinderContainer[n]; }
    };
}

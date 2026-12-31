#!/bin/bash
# build.sh OUT.apk: the app, and next to it the two mods, Lightkeeper-mod-menu.zip and Lightkeeper-custom-emotes.zip (arm64 for phones, x86_64 for emulators and Chromebooks)
# It needs what android/README.md lists, and first native code of python/ and server/build.sh. The key that signs it is LK_KEYSTORE
# (its password LK_KEYSTORE_PASS); without one it makes a key of its own, and then the app cannot replace one with another key.
# LK_RES: another folder with the pictures of java/res, for a copy with an icon of your own.
set -e; OUT=$(realpath -m "$1"); . "$(dirname "$0")/../env.sh"; J=${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}; unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS
W=$(mktemp -d); cd $AND/app
$AND/app/native/build.sh $WORK/so 2>&1 | grep -E "error" && exit 1
mkdir -p $W/classes $W/assets $W/srv/runtime $W/apk
mkdir -p $W/stubs; javac -nowarn -source 8 -target 8 -bootclasspath $J -d $W/stubs $(find java/stubs -name '*.java') 2>&1 | grep -vE "^(Note|warning|[0-9]+ warning|Picked)" || true  # classes of newer versions of Android, not for the app itself
javac -nowarn -source 8 -target 8 -bootclasspath $J:$W/stubs -d $W/classes $(find java/src -name '*.java') 2>&1 | grep -vE "^(Note|warning|[0-9]+ warning)" || true
dalvik-exchange --dex --min-sdk-version=26 --output=$W/apk/classes.dex $W/classes
cp $WORK/srv/python.zip $W/assets/
cp server/{phone,pages,take}.py server/{settings,graphics,taker,wanted}.json $W/srv/; gunzip -c $ROOT/tools/cpython311.json.gz > $W/srv/cpython311.json; cp server/settings.json $W/assets/; rsync -a --exclude __pycache__ $ROOT/server $W/srv/
# the mods are signed with the key of the app, and the server gets its public half
K=${LK_KEYSTORE:-$WORK/own.keystore}; export LK_KEYSTORE_PASS=${LK_KEYSTORE_PASS:-lightkeeper}
[ -e $K ] || keytool -genkeypair -keystore $K -storepass "$LK_KEYSTORE_PASS" -keypass "$LK_KEYSTORE_PASS" -alias app -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Lightkeeper own build" 2>/dev/null
(umask 077; openssl pkcs12 -in $K -passin env:LK_KEYSTORE_PASS -nocerts -nodes 2>/dev/null | openssl rsa -out $W/key.pem 2>/dev/null)
export LK_MOD_KEY=$(python3 -I $ROOT/tools/sign_mod.py $W/key.pem)
python3 -I $ROOT/tools/split_menu.py $W/srv/server $W/mods  # each mod is a file of its own
cp $ROOT/LICENSE $ROOT/NOTICE.md $W/srv/
(cd $W/srv; zip -q -r $W/assets/server.zip .)
[ -d licences ] && cp -r licences $W/assets/
aapt package -f -M java/AndroidManifest.xml -S ${LK_RES:-java/res} -A $W/assets -I $J -F $W/a.apk
# "density" among the configuration changes: this aapt is older than the word
(cd $W; unzip -q -o a.apk AndroidManifest.xml; python3 -c "
b = open('AndroidManifest.xml', 'rb').read(); o, n = (0x40002fff).to_bytes(4, 'little'), (0x40003fff).to_bytes(4, 'little'); assert b.count(o) >= 2; b = b.replace(o, n)
# ... and than foregroundServiceType: it stands there as initOrder, which nothing else here has
o, n = (0x0101001a).to_bytes(4, 'little'), (0x01010599).to_bytes(4, 'little'); assert b.count(o) == 1; open('AndroidManifest.xml', 'wb').write(b.replace(o, n))"; zip -q a.apk AndroidManifest.xml)
for p in arm64:arm64-v8a x86_64:x86_64; do
  mkdir -p $W/apk/lib/${p##*:}; cp $WORK/so/${p%%:*}/liblightkeeper.so $WORK/srv/${p%%:*}/liblkserver.so $W/apk/lib/${p##*:}/
  $LLVM/llvm-strip --strip-debug $W/apk/lib/${p##*:}/liblightkeeper.so
done
(cd $W/apk; zip -q -r $W/a.apk classes.dex lib)
zipalign -f 4 $W/a.apk $W/b.apk
apksigner sign --ks $K --ks-pass env:LK_KEYSTORE_PASS --min-sdk-version 30 --v2-signing-enabled true --v3-signing-enabled true --out $OUT $W/b.apk
# ... next to the app, and signed with the same key: the app takes no other (Mod.java)
alias=$(keytool -list -keystore $K -storepass "$LK_KEYSTORE_PASS" 2>/dev/null | grep -m1 PrivateKeyEntry | cut -d, -f1)
MODS=
for m in menu:mod-menu emotes:custom-emotes; do
  Z=$(dirname $OUT)/Lightkeeper-${m##*:}.zip; MODS="$MODS $Z"; rm -f $Z; (cd $W/mods/${m%%:*}; zip -q -r -D $Z .); python3 -I $ROOT/tools/sign_mod.py $Z $W/key.pem
  jarsigner -keystore $K -storepass:env LK_KEYSTORE_PASS -digestalg SHA-256 -sigalg SHA256withRSA $Z "$alias" > /dev/null
done
rm -rf $W; ls -la $OUT $MODS; apksigner verify -v --min-sdk-version 30 $OUT | head -6

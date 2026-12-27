```sh
 % APK=build/app/outputs/flutter-apk/app-debug.apk
 % OFFSET=$(python3 -c 'import struct, sys, zipfile
with zipfile.ZipFile(sys.argv[1]) as z:
    entry = z.getinfo("lib/arm64-v8a/libtarget.so")
    with open(sys.argv[1], "rb") as f:
        f.seek(entry.header_offset)
        header = f.read(30)
        name_len, extra_len = struct.unpack_from("<HH", header, 26)
        print(format(entry.header_offset + 30 + name_len + extra_len, "08x"))
' "$APK")
 % echo "Offset en el APK: $OFFSET"
    # Offset en el APK: 037a4000
 % PID=$(adb -s emulator-5554 shell pidof dev.runtimeintegritylab.runtime_integrity_lab | tr -d '\r')
 % adb -s emulator-5554 shell run-as dev.runtimeintegritylab.runtime_integrity_lab \
  cat "/proc/$PID/maps" | grep -i "$OFFSET"
    # 7b1c5f9000-7b1c5fa000 r-xp 037a4000 fe:21 41830                          /data/app/~~ELqdqifu8mIv_VGlelqfAw==/dev.runtimeintegritylab.runtime_integrity_lab-q14ACErBPgE6l0kA_dgrqQ==/base.apk
    # 7b1c5fd000-7b1c5fe000 r--p 037a4000 fe:21 41830                          /data/app/~~ELqdqifu8mIv_VGlelqfAw==/dev.runtimeintegritylab.runtime_integrity_lab-q14ACErBPgE6l0kA_dgrqQ==/base.apk
```
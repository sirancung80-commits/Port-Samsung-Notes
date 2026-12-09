import os
import re

MANIFEST_PATH = "decompiled/AndroidManifest.xml"

def write_java(base_dir, pkg, cls_name, code):
    folder = os.path.join(base_dir, *pkg.split("."))
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, f"{cls_name}.java"), "w", encoding="utf-8") as f:
        f.write(code)

def patch_manifest_and_generate_java():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        raw = f.read()

    pkg_match = re.search(r'<manifest\b[^>]*\bpackage="([^"]+)"', raw)
    orig_pkg = pkg_match.group(1) if pkg_match else "com.samsung.android.app.notes"

    app_tag_match = re.search(r'<application\b[^>]*>', raw)
    app_tag = app_tag_match.group(0) if app_tag_match else "<application>"
    app_name_match = re.search(r'\bandroid:name="([^"]+)"', app_tag)
    orig_app = app_name_match.group(1) if app_name_match else "android.app.Application"

    if orig_app.startswith("."):
        orig_app = orig_pkg + orig_app
    elif "." not in orig_app:
        orig_app = orig_pkg + "." + orig_app

    # Ganti Application utama ke PortApplication tanpa mengubah nama paket asli
    if app_name_match:
        new_app_tag = re.sub(r'\bandroid:name="[^"]+"', 'android:name="com.port.samsung.notes.PortApplication"', app_tag, count=1)
    else:
        new_app_tag = app_tag.replace("<application", '<application android:name="com.port.samsung.notes.PortApplication"', 1)
    raw = raw.replace(app_tag, new_app_tag, 1)

    # Hapus atribut sistem yang memicu error aapt2 atau blokir HP non-Samsung
    raw = re.sub(r'\s+android:sharedUserId="[^"]*"', "", raw)
    raw = re.sub(r'\s+android:compileSdkVersion="[^"]*"', "", raw)
    raw = re.sub(r'\s+android:compileSdkVersionCodename="[^"]*"', "", raw)
    raw = re.sub(r'\s+platformBuildVersionCode="[^"]*"', "", raw)
    raw = re.sub(r'\s+platformBuildVersionName="[^"]*"', "", raw)

    # Pastikan pustaka native .so bisa dibaca di Android 5 sampai Android 16
    if 'android:extractNativeLibs=' in raw:
        raw = re.sub(r'android:extractNativeLibs="[^"]*"', 'android:extractNativeLibs="true"', raw)
    else:
        raw = raw.replace("<application ", '<application android:extractNativeLibs="true" ', 1)

    # Hapus izin eksklusif Samsung yang ditolak saat instalasi di Infinix
    raw = re.sub(r'<uses-permission[^>]*android:name="(?:com\.samsung\.|com\.sec\.)[^"]*"[^>]*/?>', "", raw)
    raw = re.sub(r'<permission[^>]*android:name="(?:com\.samsung\.|com\.sec\.)[^"]*"[^>]*/?>', "", raw)

    # Jadikan library Samsung opsional agar tidak gagal verifikasi
    def make_lib_optional(match):
        tag = match.group(0)
        if 'android:required=' in tag:
            return re.sub(r'android:required="[^"]*"', 'android:required="false"', tag)
        return tag.replace("<uses-library ", '<uses-library android:required="false" ', 1)

    raw = re.sub(r'<uses-library\b[^>]*>', make_lib_optional, raw)

    # Arahkan referensi resource (termasuk resource privat @*) ke paket asli di base.apk
    raw = re.sub(
        rf'@(?!\*|android:|{re.escape(orig_pkg)}:)([a-zA-Z0-9_]+)/',
        rf'@*{orig_pkg}:\1/',
        raw
    )

    # Tambahkan android:exported="true" pada komponen ber-intent-filter (wajib Android 12 - 16)
    def add_exported(match):
        block = match.group(0)
        if "<intent-filter" in block and "android:exported=" not in block:
            block = re.sub(r'^<(activity|activity-alias|service|receiver)\b', r'<\1 android:exported="true"', block, count=1)
        return block

    raw = re.sub(r'<(activity|activity-alias|service|receiver)\b[\s\S]*?</\1>', add_exported, raw)

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        f.write(raw)

    # 1. Buat stub superclass jika Application asli bukan android.app.Application
    if orig_app != "android.app.Application":
        parts = orig_app.split(".")
        cls_name = parts[-1]
        pkg_name = ".".join(parts[:-1])
        write_java("stub_src", pkg_name, cls_name, f"package {pkg_name};\npublic class {cls_name} extends android.app.Application {{}}\n")

    # 2. Buat stub API sistem Samsung One UI agar tidak NoClassDefFoundError di Infinix
    write_java("port_src", "com.samsung.android.feature", "SemFloatingFeature", """package com.samsung.android.feature;
public class SemFloatingFeature {
    private static final SemFloatingFeature INSTANCE = new SemFloatingFeature();
    public static SemFloatingFeature getInstance() { return INSTANCE; }
    public boolean getBoolean(String tag) { return false; }
    public boolean getBoolean(String tag, boolean def) { return def; }
    public String getString(String tag) { return ""; }
    public String getString(String tag, String def) { return def; }
    public int getInt(String tag) { return 0; }
    public int getInt(String tag, int def) { return def; }
}
""")

    write_java("port_src", "com.samsung.android.feature", "SemCscFeature", """package com.samsung.android.feature;
public class SemCscFeature {
    private static final SemCscFeature INSTANCE = new SemCscFeature();
    public static SemCscFeature getInstance() { return INSTANCE; }
    public boolean getBoolean(String tag) { return false; }
    public boolean getBoolean(String tag, boolean def) { return def; }
    public String getString(String tag) { return ""; }
    public String getString(String tag, String def) { return def; }
    public int getInt(String tag) { return 0; }
    public int getInt(String tag, int def) { return def; }
}
""")

    write_java("port_src", "android.os", "SemSystemProperties", """package android.os;
public class SemSystemProperties {
    public static String get(String key) { return ""; }
    public static String get(String key, String def) { return def; }
    public static int getInt(String key, int def) { return def; }
    public static long getLong(String key, long def) { return def; }
    public static boolean getBoolean(String key, boolean def) { return def; }
}
""")

    write_java("port_src", "com.samsung.android.emergencymode", "SemEmergencyManager", """package com.samsung.android.emergencymode;
import android.content.Context;
public class SemEmergencyManager {
    private static final SemEmergencyManager INSTANCE = new SemEmergencyManager();
    public static SemEmergencyManager getInstance(Context ctx) { return INSTANCE; }
    public static boolean isEmergencyMode(Context ctx) { return false; }
    public boolean isEmergencyMode() { return false; }
}
""")

    write_java("port_src", "com.samsung.android.sepunion", "SemUnionManager", """package com.samsung.android.sepunion;
import android.os.IBinder;
public class SemUnionManager {
    public IBinder getSemSystemService(String name) { return null; }
}
""")

    # 3. Buat PortApplication untuk spoofing merek HP & menyimpan log error ke Download
    java_code = f"""package com.port.samsung.notes;

import android.os.Environment;
import java.io.File;
import java.io.FileWriter;
import java.io.PrintWriter;
import java.lang.reflect.Field;

public class PortApplication extends {orig_app} {{
    static {{
        spoof("MANUFACTURER", "samsung");
        spoof("BRAND", "samsung");
        spoof("DEVICE", "a51");
        spoof("PRODUCT", "a51nsxx");
        installCrashLogger();
    }}

    @Override
    public void onCreate() {{
        installCrashLogger();
        try {{
            super.onCreate();
        }} catch (Throwable t) {{
            writeCrash(t);
        }}
    }}

    private static void spoof(String fieldName, String value) {{
        try {{
            Field f = android.os.Build.class.getDeclaredField(fieldName);
            f.setAccessible(true);
            f.set(null, value);
        }} catch (Throwable ignored) {{}}
    }}

    private static void installCrashLogger() {{
        final Thread.UncaughtExceptionHandler prev = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler(new Thread.UncaughtExceptionHandler() {{
            @Override
            public void uncaughtException(Thread t, Throwable e) {{
                writeCrash(e);
                if (prev != null) prev.uncaughtException(t, e);
            }}
        }});
    }}

    private static void writeCrash(Throwable t) {{
        try {{
            File dir = Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS);
            if (!dir.exists()) dir.mkdirs();
            File f = new File(dir, "notes_crash.txt");
            PrintWriter pw = new PrintWriter(new FileWriter(f, false));
            t.printStackTrace(pw);
            pw.close();
        }} catch (Throwable ignored) {{}}
    }}
}}
"""
    write_java("port_src", "com.port.samsung.notes", "PortApplication", java_code)
    print(f"[OK] Manifest & stub One UI siap (induk: {orig_app})")

if __name__ == "__main__":
    patch_manifest_and_generate_java()

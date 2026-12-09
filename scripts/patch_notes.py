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

    # Lengkapi nama class berawalan titik (.) agar tidak error saat nama paket diganti
    raw = re.sub(r'(\bandroid:name=")\.([^"]+)"', rf'\1{orig_pkg}.\2"', raw)

    # Arahkan Application ke PortApplication yang mewarisi class Application asli Samsung Notes
    if app_name_match:
        new_app_tag = re.sub(r'\bandroid:name="[^"]+"', 'android:name="com.port.samsung.notes.PortApplication"', app_tag, count=1)
    else:
        new_app_tag = app_tag.replace("<application", '<application android:name="com.port.samsung.notes.PortApplication"', 1)
    raw = raw.replace(app_tag, new_app_tag, 1)

    raw = re.sub(r'\s+android:sharedUserId="[^"]*"', "", raw)
    raw = re.sub(r'\s+android:compileSdkVersion="[^"]*"', "", raw)
    raw = re.sub(r'\s+android:compileSdkVersionCodename="[^"]*"', "", raw)
    raw = re.sub(r'\s+platformBuildVersionCode="[^"]*"', "", raw)
    raw = re.sub(r'\s+platformBuildVersionName="[^"]*"', "", raw)

    if 'android:extractNativeLibs=' in raw:
        raw = re.sub(r'android:extractNativeLibs="[^"]*"', 'android:extractNativeLibs="true"', raw)
    else:
        raw = raw.replace("<application ", '<application android:extractNativeLibs="true" ', 1)

    # Jadikan library Samsung opsional agar lolos verifikasi di One UI versi lama
    def make_lib_optional(match):
        tag = match.group(0)
        if 'android:required=' in tag:
            return re.sub(r'android:required="[^"]*"', 'android:required="false"', tag)
        return tag.replace("<uses-library ", '<uses-library android:required="false" ', 1)

    raw = re.sub(r'<uses-library\b[^>]*>', make_lib_optional, raw)

    # Arahkan referensi resource ke paket asli di base.apk
    raw = re.sub(
        rf'@(?!\*|android:|{re.escape(orig_pkg)}:)([a-zA-Z0-9_]+)/',
        rf'@*{orig_pkg}:\1/',
        raw
    )

    # Ubah authorities provider agar tidak bentrok dengan Samsung Notes bawaan A20
    raw = re.sub(rf'(android:authorities="[^"]*?){re.escape(orig_pkg)}', r'\1com.port.samsung.notes', raw)

    def add_exported(match):
        block = match.group(0)
        if "<intent-filter" in block and "android:exported=" not in block:
            block = re.sub(r'^<(activity|activity-alias|service|receiver)\b', r'<\1 android:exported="true"', block, count=1)
        return block

    raw = re.sub(r'<(activity|activity-alias|service|receiver)\b[\s\S]*?</\1>', add_exported, raw)

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        f.write(raw)

    # Stub hanya dipakai saat kompilasi javac dan TIDAK dimasukkan ke dalam APK
    if orig_app != "android.app.Application":
        parts = orig_app.split(".")
        cls_name = parts[-1]
        pkg_name = ".".join(parts[:-1])
        write_java("stub_src", pkg_name, cls_name, f"package {pkg_name};\npublic class {cls_name} extends android.app.Application {{}}\n")

    java_code = f"""package com.port.samsung.notes;

import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import java.io.PrintWriter;
import java.io.StringWriter;

public class PortApplication extends {orig_app} {{
    private static ClipboardManager sClipboard;

    static {{
        installCrashLogger();
    }}

    @Override
    protected void attachBaseContext(Context base) {{
        try {{
            sClipboard = (ClipboardManager) base.getSystemService(Context.CLIPBOARD_SERVICE);
        }} catch (Throwable ignored) {{}}
        installCrashLogger();
        try {{
            super.attachBaseContext(base);
        }} catch (Throwable t) {{
            handleCrash(t);
        }}
    }}

    @Override
    public void onCreate() {{
        installCrashLogger();
        try {{
            super.onCreate();
        }} catch (Throwable t) {{
            handleCrash(t);
        }}
    }}

    private static void installCrashLogger() {{
        final Thread.UncaughtExceptionHandler prev = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler(new Thread.UncaughtExceptionHandler() {{
            @Override
            public void uncaughtException(Thread t, Throwable e) {{
                handleCrash(e);
                if (prev != null) prev.uncaughtException(t, e);
            }}
        }});
    }}

    private static void handleCrash(Throwable t) {{
        try {{
            StringWriter sw = new StringWriter();
            t.printStackTrace(new PrintWriter(sw));
            if (sClipboard != null) {{
                sClipboard.setPrimaryClip(ClipData.newPlainText("NotesCrash", sw.toString()));
            }}
        }} catch (Throwable ignored) {{}}
    }}
}}
"""
    write_java("port_src", "com.port.samsung.notes", "PortApplication", java_code)
    print(f"[OK] Patch khusus Galaxy A20 siap (induk: {orig_app})")

if __name__ == "__main__":
    patch_manifest_and_generate_java()

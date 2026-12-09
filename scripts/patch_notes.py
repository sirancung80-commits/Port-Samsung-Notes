import os
import re

MANIFEST_PATH = "decompiled/AndroidManifest.xml"

def patch_manifest_and_generate_java():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        raw = f.read()

    # Ambil nama package asli dan nama class Application asli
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

    # Lengkapi nama class berawalan titik (.) agar tidak error saat package diganti
    raw = re.sub(r'(\bandroid:name=")\.([^"]+)"', rf'\1{orig_pkg}.\2"', raw)

    # Ganti Application utama ke PortApplication agar HP terbaca sebagai Samsung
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

    # Arahkan referensi resource (termasuk @*) ke paket asli di base.apk
    raw = re.sub(
        rf'@(?!\*|android:|{re.escape(orig_pkg)}:)([a-zA-Z0-9_]+)/',
        rf'@*{orig_pkg}:\1/',
        raw
    )

    # Ubah authorities provider agar tidak bentrok dengan aplikasi bawaan
    raw = re.sub(rf'(android:authorities="[^"]*?){re.escape(orig_pkg)}', r'\1com.port.samsung.notes', raw)

    # Tambahkan android:exported="true" pada komponen ber-intent-filter (wajib Android 12 - 16)
    def add_exported(match):
        block = match.group(0)
        if "<intent-filter" in block and "android:exported=" not in block:
            block = re.sub(r'^<(activity|activity-alias|service|receiver)\b', r'<\1 android:exported="true"', block, count=1)
        return block

    raw = re.sub(r'<(activity|activity-alias|service|receiver)\b[\s\S]*?</\1>', add_exported, raw)

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        f.write(raw)

    # Buat stub superclass jika Application asli bukan android.app.Application
    if orig_app != "android.app.Application":
        parts = orig_app.split(".")
        cls_name = parts[-1]
        pkg_name = ".".join(parts[:-1])
        stub_dir = os.path.join("stub_src", *parts[:-1])
        os.makedirs(stub_dir, exist_ok=True)
        with open(os.path.join(stub_dir, f"{cls_name}.java"), "w", encoding="utf-8") as f:
            f.write(f"package {pkg_name};\npublic class {cls_name} extends android.app.Application {{}}\n")

    # Buat PortApplication.java untuk menyamarkan merek HP saat aplikasi dijalankan
    port_dir = os.path.join("port_src", "com", "port", "samsung", "notes")
    os.makedirs(port_dir, exist_ok=True)
    java_code = f"""package com.port.samsung.notes;

import java.lang.reflect.Field;

public class PortApplication extends {orig_app} {{
    static {{
        spoof("MANUFACTURER", "samsung");
        spoof("BRAND", "samsung");
        spoof("DEVICE", "a51");
        spoof("PRODUCT", "a51nsxx");
    }}

    private static void spoof(String fieldName, String value) {{
        try {{
            Field f = android.os.Build.class.getDeclaredField(fieldName);
            f.setAccessible(true);
            f.set(null, value);
        }} catch (Throwable ignored) {{}}
    }}
}}
"""
    with open(os.path.join(port_dir, "PortApplication.java"), "w", encoding="utf-8") as f:
        f.write(java_code)

    print(f"[OK] Manifest siap & PortApplication dibuat (induk: {orig_app})")

if __name__ == "__main__":
    patch_manifest_and_generate_java()

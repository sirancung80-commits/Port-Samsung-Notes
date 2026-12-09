import os
import re
import glob

DECOMPILED_DIR = "decompiled"
MANIFEST_PATH = os.path.join(DECOMPILED_DIR, "AndroidManifest.xml")

def patch_manifest():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        raw = f.read()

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

    # Arahkan referensi resource @type/nama ke paket asli di base.apk agar aapt2 mengenali ID-nya
    raw = re.sub(
        r'@(?!android:|com\.samsung\.android\.app\.notes:)([a-zA-Z0-9_]+)/',
        r'@com.samsung.android.app.notes:\1/',
        raw
    )

    # Ubah authorities provider agar tidak bentrok dengan aplikasi bawaan
    raw = re.sub(r'(android:authorities="[^"]*?)com\.samsung\.android\.app\.notes', r'\1com.port.samsung.notes', raw)

    # Tambahkan android:exported="true" pada komponen ber-intent-filter (wajib Android 12 - 16)
    def add_exported(match):
        block = match.group(0)
        if "<intent-filter" in block and "android:exported=" not in block:
            block = re.sub(r'^<(activity|activity-alias|service|receiver)\b', r'<\1 android:exported="true"', block, count=1)
        return block

    raw = re.sub(r'<(activity|activity-alias|service|receiver)\b[\s\S]*?</\1>', add_exported, raw)

    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        f.write(raw)
    print("[OK] AndroidManifest.xml berhasil disiapkan")

def patch_smali_checks():
    smali_files = glob.glob(os.path.join(DECOMPILED_DIR, "smali*", "**", "*.smali"), recursive=True)
    count = 0
    for path in smali_files:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            data = f.read()

        original = data
        data = data.replace("sget-object v0, Landroid/os/Build;->MANUFACTURER:Ljava/lang/String;", 'const-string v0, "samsung"')
        data = data.replace("sget-object v0, Landroid/os/Build;->BRAND:Ljava/lang/String;", 'const-string v0, "samsung"')

        if data != original:
            with open(path, "w", encoding="utf-8") as f:
                f.write(data)
            count += 1

    print(f"[OK] {count} file smali berhasil disamarkan menjadi Samsung")

if __name__ == "__main__":
    patch_manifest()
    patch_smali_checks()

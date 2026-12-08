import os
import re
import glob
import xml.etree.ElementTree as ET

DECOMPILED_DIR = "decompiled"

def patch_apktool_yml():
    yml_path = os.path.join(DECOMPILED_DIR, "apktool.yml")
    with open(yml_path, "r", encoding="utf-8") as f:
        content = f.read()

    # Atur batas minimum Android 5.0 (API 21) dan target Android 16 (API 36)
    content = re.sub(r"minSdkVersion:\s*['\"]?\d+['\"]?", "minSdkVersion: '21'", content)
    content = re.sub(r"targetSdkVersion:\s*['\"]?\d+['\"]?", "targetSdkVersion: '36'", content)

    with open(yml_path, "w", encoding="utf-8") as f:
        f.write(content)
    print("[OK] Versi SDK diubah ke minSdk 21 - targetSdk 36")

def patch_manifest():
    manifest_path = os.path.join(DECOMPILED_DIR, "AndroidManifest.xml")
    ET.register_namespace("android", "http://schemas.android.com/apk/res/android")
    tree = ET.parse(manifest_path)
    root = tree.getroot()
    ns = "{http://schemas.android.com/apk/res/android}"

    # Hapus sharedUserId agar tidak bentrok tanda tangan di HP non-Samsung
    if ns + "sharedUserId" in root.attrib:
        del root.attrib[ns + "sharedUserId"]

    # Ubah nama paket agar bisa diinstal tanpa bentrok dengan aplikasi bawaan
    old_pkg = root.attrib.get("package", "com.samsung.android.app.notes")
    new_pkg = "com.port.samsung.notes"
    root.attrib["package"] = new_pkg

    # Hapus izin khusus Samsung yang ditolak sistem Infinix (XOS)
    blocked_prefixes = ("com.samsung.", "com.sec.")
    for elem in list(root):
        tag = elem.tag.split("}")[-1]
        name = elem.attrib.get(ns + "name", "")
        if tag in ("uses-permission", "permission") and name.startswith(blocked_prefixes):
            root.remove(elem)
        elif tag == "uses-library":
            elem.attrib[ns + "required"] = "false"

    # Wajib untuk Android 12 - 16: pastikan komponen ber-intent-filter memiliki android:exported
    app_elem = root.find("application")
    if app_elem is not None:
        for comp in app_elem:
            tag = comp.tag.split("}")[-1]
            if tag in ("activity", "activity-alias", "service", "receiver"):
                has_intent = comp.find("intent-filter") is not None
                if has_intent and (ns + "exported") not in comp.attrib:
                    comp.attrib[ns + "exported"] = "true"

    tree.write(manifest_path, encoding="utf-8", xml_declaration=True)

    with open(manifest_path, "r", encoding="utf-8") as f:
        raw = f.read()
    raw = raw.replace(old_pkg + ".", new_pkg + ".")
    with open(manifest_path, "w", encoding="utf-8") as f:
        f.write(raw)

    print("[OK] AndroidManifest.xml berhasil dimodifikasi")

def patch_smali_checks():
    # Samarkan identitas Infinix agar terbaca sebagai HP Samsung oleh aplikasi
    smali_files = glob.glob(os.path.join(DECOMPILED_DIR, "smali*", "**", "*.smali"), recursive=True)
    count = 0
    for path in smali_files:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            data = f.read()

        original = data
        data = data.replace(
            "sget-object v0, Landroid/os/Build;->MANUFACTURER:Ljava/lang/String;",
            'const-string v0, "samsung"'
        )
        data = data.replace(
            "sget-object v0, Landroid/os/Build;->BRAND:Ljava/lang/String;",
            'const-string v0, "samsung"'
        )

        if data != original:
            with open(path, "w", encoding="utf-8") as f:
                f.write(data)
            count += 1

    print(f"[OK] {count} file smali berhasil disamarkan menjadi Samsung")

if __name__ == "__main__":
    patch_apktool_yml()
    patch_manifest()
    patch_smali_checks()

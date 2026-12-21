"""Guard the installation and pairing contract used by existing Aethora phones."""
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
ANDROID = "{http://schemas.android.com/apk/res/android}"


def verify(root=ROOT):
    manifest = ET.parse(root / "android/AndroidManifest.xml").getroot()
    activity = manifest.find("application/activity")
    if manifest.get("package") != "local.momtv.remote" or activity.get(ANDROID+"name") != ".Remote":
        raise ValueError("Changing package or activity identity needs an upgrade migration.")
    version = manifest.get(ANDROID+"versionName")
    code = int(manifest.get(ANDROID+"versionCode"))
    if code < 22 or (version != "2.0.0" and code <= 22):
        raise ValueError("The next Android release must increase versionCode beyond 22.")
    host = (root / "core/__init__.py").read_text(encoding="utf-8")
    if f'__version__ = "{version}"' not in host:
        raise ValueError("Host and remote versions disagree.")
    required = {
        "android/Remote.java": ['getPreferences(0)', 'String alias = "momtv-device"',
                                'getString("host"', 'host.getBytes(UTF_8)', '"HmacSHA256"'],
        "core/phone.py": ['"LOCALAPPDATA"', '"MOM-TV"', '"host.pem"', '"phones.json"', '180 * 86400'],
        "scripts/android_identity.ps1": [
            "cd1af9d7d0bf3dbd6946347c0ec1d6a856ec0c21a75a4e60a74a4d808f58faff",
            "0339bd481b0cf0552c0ddf476eb1e05b4e4b459a05a88f4a21e8bdb722e9d74f"],
    }
    for path, markers in required.items():
        source = (root / path).read_text(encoding="utf-8")
        for marker in markers:
            if marker not in source:
                raise ValueError(f"Review upgrade compatibility before changing {path}: {marker}")
    return version


if __name__ == "__main__":
    print("Installation and pairing markers verified for", verify())

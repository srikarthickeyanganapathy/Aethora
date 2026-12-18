"""Stage locally supplied Aethvyr releases with stable unpacked IDs for one-file builds."""
import json
from pathlib import Path
from shutil import copyfile
import os
from tempfile import mkdtemp
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "playerstreamextension"
KEY = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA5EZyKzMWdgCHWdoreWPPe0ZXKGA6sNvlNFDNawsJSjsD2pvXx9X7AAmkMVyc/M19G4YN+9LsjFjlMqCMledmyBw0nFRKWuCjINAVnr07BBOWR00X8CV6rDNtfA/mtQ7b0FgNxY3B/YTHHwrUCo5e4Fe755Qukcm6Q02YcjrQhI5KLSQk16X0qAusveuQ/PG1sUhvH71JuXsyaVBJaadEd0wagTbU4zj0gsBxeRWBHF+MFNgD594P5a4ZihiBlPbQLl7bgpafBEvQmJJIyQFZyqSeuxZHMbjqubNyux6A8ozeLArNQ1kl4OsxUg9eJ3iNyWMq/zaUfsabCGgp359hnQIDAQAB"

VERSION = "2.10.6"


def stage():
    source = Path(os.environ.get("MOMTV_PLAYER_SOURCE", SOURCE))
    archive_path = source / "dist" / f"aethvyr-chrome-{VERSION}.zip"
    # Never mix files from previous builds into the packaged extension.
    folder = ROOT / "build"
    folder.mkdir(exist_ok=True)
    target = Path(mkdtemp(prefix="player-", dir=folder))
    with ZipFile(archive_path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["version"] != VERSION or manifest["short_name"] != "Aethvyr":
            raise ValueError("Expected Aethvyr 2.10.6")
        archive.extractall(target)
    manifest.setdefault("key", KEY)
    (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    copyfile(source / "LICENSE", target / "LICENSE.txt")
    return target


if __name__ == "__main__":
    print(stage())

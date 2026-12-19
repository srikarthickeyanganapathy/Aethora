"""Collect the two local release candidates without profiles, logs or obsolete builds."""
from hashlib import file_digest
import json
import os
from pathlib import Path
from shutil import copyfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SOURCE = Path(os.environ.get("MOMTV_PLAYER_SOURCE", ROOT.parent / "playerstreamextension"))


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def collect(name, files):
    output = DIST / "releases" / name
    output.mkdir(parents=True, exist_ok=True)
    expected = {p.name for p in files} | {"SHA256SUMS.txt"}
    if any(p.name not in expected or p.is_symlink() for p in output.iterdir()):
        raise ValueError(f"Unexpected entries in {output}. Choose a clean release directory.")
    lines = []
    for src in files:
        dst = output / src.name
        copyfile(src, dst)
        digest = checksum(dst)
        if digest != checksum(src):
            raise ValueError(f"Copy failed for {src.name}")
        lines.append(f"{digest}  {src.name}\n")
    (output / "SHA256SUMS.txt").write_text("".join(lines), encoding="ascii", newline="\n")
    print(output)


def collect_mom_tv(version, *, unsigned=False, legacy=False):
    """Hash the final bytes of each intended track. Never mix CI and signed APKs."""
    if unsigned and legacy:
        raise ValueError("Unsigned CI review builds have no legacy signer")
    name = f"MOM-TV-{version}"
    suffixes = [".exe", "-unsigned.apk" if unsigned else ".apk", "-windows-source.zip"]
    if legacy:
        suffixes.append("-legacy.apk")
    collect(name, [DIST / (name + suffix) for suffix in suffixes])


if __name__ == "__main__":
    packages = [SOURCE / "dist" / f"aethvyr-{target}-2.10.6.zip" for target in ("chrome", "firefox")]
    for package in packages:
        with ZipFile(package) as archive:
            manifest = json.loads(archive.read("manifest.json"))
            if manifest.get("version") != "2.10.6" or manifest.get("short_name") != "Aethvyr" or archive.testzip():
                raise ValueError(f"Unexpected package {package}")
    collect("Aethvyr-2.10.6", packages)
    collect_mom_tv("2.0.0")

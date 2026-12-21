"""Build a Windows source distribution without profile or pairing data."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "app.py", "windows_host.py", "Start-Aethora.cmd", "server.py", "requirements.txt", "requirements-live.txt", "README.md", "SECURITY.md", "LICENSE",
)


def main():
    output = ROOT / "dist" / "Aethora-3.0.0-windows-source.zip"
    output.parent.mkdir(exist_ok=True)
    files = [ROOT / name for name in FILES]
    files += sorted((ROOT / "web").glob("*.*"))
    files.append(ROOT / "core/site_player.js")
    files += sorted((ROOT / "core").glob("*.py"))
    files += sorted((ROOT / "docs").glob("*.md"))
    files.append(ROOT / "scripts/live_phone_fixture.py")
    files.extend([ROOT / "scripts/build_controls.ps1", ROOT / "scripts/TouchControls.cs"])
    temporary = output.with_suffix(".tmp")
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as package:
            for path in files:
                from zipfile import ZipInfo
                name = (Path("Aethora") / path.relative_to(ROOT)).as_posix()
                package.writestr(ZipInfo(name), path.read_bytes(), compress_type=ZIP_DEFLATED)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    print(output)


if __name__ == "__main__":
    main()

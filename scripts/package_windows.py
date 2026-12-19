"""Build a Windows source distribution without profile or pairing data."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "app.py", "windows_host.py", "Start-MOM-TV.cmd", "server.py", "requirements.txt", "requirements-live.txt", "README.md",
)


def main():
    output = ROOT / "dist" / "MOM-TV-1.11-windows-source.zip"
    output.parent.mkdir(exist_ok=True)
    files = [ROOT / name for name in FILES]
    files += sorted((ROOT / "web").glob("*.*"))
    files += sorted((ROOT / "core").glob("*.py"))
    files += sorted((ROOT / "docs").glob("*.md"))
    files.extend(ROOT / "scripts" / script for script in
                 ("live_phone_fixture.py", "prepare_voice.py", "benchmark_voice.py"))
    files.extend((ROOT / "docs" / "voice-licenses").glob("*.txt"))
    files.extend([ROOT / "scripts/build_controls.ps1", ROOT / "scripts/TouchControls.cs"])
    temporary = output.with_suffix(".tmp")
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as package:
            for path in files:
                package.write(path, (Path("mom-tv") / path.relative_to(ROOT)).as_posix())
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
    print(output)


if __name__ == "__main__":
    main()

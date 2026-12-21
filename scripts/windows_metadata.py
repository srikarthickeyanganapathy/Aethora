"""Prepare version resources and the notice bundle for a locked Windows build."""
from importlib.metadata import distribution
from pathlib import Path
import sys

from check_upgrade import ROOT, verify


def notices(player):
    yield "Aethora", ROOT / "LICENSE"
    yield "Python", Path(sys.base_prefix) / "LICENSE.txt"
    for filename in ("LICENSE.txt", "lib/SHAKA-LICENSE.txt", "player/ANIME4K-LICENSE.txt"):
        yield f"Aethvyr 3.0.0 / {filename}", player / filename
    for pin in (ROOT / "requirements-build.lock").read_text().splitlines():
        name, version = pin.split("==")
        package = distribution(name)
        if package.version != version:
            raise ValueError(f"Build requires {pin}")
        if name == "pypng":
            yield pin, package.locate_file("png.py")
            continue
        files = [f for f in package.files if ".dist-info/" in str(f) and
                 f.name.lower().startswith(("license", "licence", "copying", "notice"))]
        if not files:
            raise ValueError(f"Missing license notice for {pin}")
        for file in sorted(files):
            yield f"{pin} / {file}", file.locate()


def prepare(player):
    version = verify()
    numbers = tuple(map(int, version.split("."))) + (0,)
    if len(numbers) != 4:
        raise ValueError("Expected a three-part release version")
    build = ROOT / "build"
    blocks = ["Aethora and build dependencies (includes build-only tools)"]
    for label, path in notices(player):
        content = path.read_text(encoding="utf-8-sig")
        if label.startswith("pypng=="):
            content = content.split('"""', 1)[0]
        if not content.strip():
            raise ValueError(f"Empty notice for {label}")
        blocks.append(f"--- {label} ---\n{content}")
    (build / "NOTICE.txt").write_text("\n\n".join(blocks), encoding="utf8")
    resource = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}),
  kids=[StringFileInfo([StringTable('040904B0', [
    StringStruct('ProductName', 'Aethora'),
    StringStruct('FileDescription', 'Aethora Windows host'),
    StringStruct('ProductVersion', '{version}'),
    StringStruct('FileVersion', '{version}'),
    StringStruct('OriginalFilename', 'Aethora-{version}.exe')
  ])]), VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"""
    (build / "windows-version.txt").write_text(resource, encoding="utf8")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))

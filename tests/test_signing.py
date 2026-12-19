"""Upgrade and packaging checks. No real signing key is required."""
import shutil

import pytest

from scripts.check_upgrade import ROOT, verify


def test_upgrade_markers():
    assert verify()


@pytest.mark.parametrize("path,marker", [
    ("android/AndroidManifest.xml", "local.momtv.remote"),
    ("android/Remote.java", "momtv-device"),
    ("core/phone.py", "phones.json"),
    ("core/phone.py", "host.pem"),
    ("scripts/android_identity.ps1", "cd1af9d7"),
    ("scripts/android_identity.ps1", "0339bd48"),
])
def test_migration_required_for_identity_change(tmp_path, path, marker):
    for name in ["android/AndroidManifest.xml", "android/Remote.java", "core/__init__.py",
                 "core/phone.py", "scripts/android_identity.ps1"]:
        dest = tmp_path / name
        dest.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, dest)
    target = tmp_path / path
    target.write_text(target.read_text(encoding="utf8").replace(marker, "changed"), encoding="utf8")
    with pytest.raises(ValueError):
        verify(tmp_path)


def test_no_automatic_key_creation_or_publication():
    script = (ROOT / "scripts/build_android.ps1").read_text(encoding="utf8")
    workflow = (ROOT / ".github/workflows/verify.yml").read_text(encoding="utf8")
    assert "-genkeypair" not in script and "development.p12" not in script
    assert "build_android.ps1 -Unsigned" in workflow
    assert "contents: write" not in workflow
    assert "vars.SIGNPATH_ENABLED == 'true'" in workflow
    assert "environment: windows-signing" in workflow
    assert "request_signing:" in workflow and "default: false" in workflow


def test_two_track_hashes(tmp_path, monkeypatch):
    from scripts import release_candidates as packaging
    monkeypatch.setattr(packaging, "DIST", tmp_path)
    for suffix in (".exe", ".apk", "-legacy.apk", "-windows-source.zip"):
        (tmp_path / ("MOM-TV-test" + suffix)).write_bytes(suffix.encode())
    packaging.collect_mom_tv("test", legacy=True)
    directory = tmp_path / "releases" / "MOM-TV-test"
    lines = (directory / "SHA256SUMS.txt").read_text().splitlines()
    assert len(lines) == 4
    for line in lines:
        digest, name = line.split("  ")
        assert digest == packaging.checksum(directory / name)
    with pytest.raises(ValueError):
        packaging.collect_mom_tv("test", legacy=True, unsigned=True)

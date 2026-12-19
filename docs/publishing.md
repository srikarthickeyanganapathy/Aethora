# Repository descriptions and release checklist

## LaptopToSmartTV

**GitHub About**

Turn a Windows laptop into a TV media center with an Android remote, Wi-Fi pairing, voice search, touch trackpad, Live Screen and Aethvyr playback.

**Suggested release title**

MOM TV v2.0.0 — Tamil and Tanglish Voice Control, Hands-Free Playback and Live Screen

Use [the release body](release-2.0.0.md) with tag `v2.0.0` on the reviewed MOM TV commit. Attach the EXE, APK, Windows runtime source ZIP and checksums after signing and device checks. Local builds without `-Release` use a development Android key and an unsigned Windows executable.

## Package and verify

Run the [Windows and Android build steps](development.md), then run `python scripts/package_windows.py`. The release ZIP contains runtime source and active documentation. Historical notes and prior model license notices remain under `docs/archive/` in Git.

Use the following command from the repository root to collect only MOM TV assets. The destination must be clean. The collector refuses unexpected files and checks every copy.

```powershell
.venv\Scripts\python -c "from scripts.release_candidates import DIST,collect; n='MOM-TV-2.0.0'; collect(n,[DIST/(n+s) for s in ('.exe','.apk','-windows-source.zip')])"
```

Publish the three packages and `SHA256SUMS.txt`. Compare GitHub's SHA-256 digests to the local files. Confirm the release is public, marked latest and points to the reviewed commit. Document any replacements in the release body so existing users know which files changed.

## Before publication

- Review the exact Git diff and file list. Exclude personal settings, private keys, pairing records, browser profiles, logs and generated caches. The old tracked token is obsolete and should stay deleted.
- Test a fresh phone pairing and an upgrade, a host restart, touch mapping, WebRTC fallback and playback on the target TV. Check that a TV-only phone cannot access Windows.
- Choose the production Android signing identity before distributing upgrades. Verify Windows signing status and package provenance. Regenerate checksums after any signing or rebuild.
- Publish only the contents intended for each project. Do not upload the entire dist folder. It can contain private local runtime data, earlier versions and development builds.

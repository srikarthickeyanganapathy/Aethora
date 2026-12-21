# Repository descriptions and release checklist

## LaptopToSmartTV

**GitHub About**

Turn a Windows laptop into a TV media center with an Android remote, Wi-Fi pairing, voice search, touch trackpad, Live Screen and Aethvyr playback.

**Suggested release title**

Aethora v3.0.0 — Tamil and Tanglish Voice Control, Hands-Free Playback and Live Screen

Use [the release body](release-3.0.0.md) with tag `v3.0.0` on the reviewed Aethora commit. Attach the EXE, APK, Windows runtime source ZIP and checksums after signing and device checks. Read the [Code signing policy](code-signing.md) and [signing runbook](signing-operations.md). Include links to the signing and privacy policies on future download pages.

## Package and verify

Run the [Windows and Android build steps](development.md), then run `python scripts/package_windows.py`. Include a [Code signing policy](code-signing.md) link in every release description. The release ZIP contains runtime source and active documentation. Historical notes and prior model license notices remain under `docs/archive/` in Git.

For a future two-track update, first build and verify both APKs. Use a clean output folder. The following command reads the reviewed version from the repository and includes both APKs, the EXE and the runtime ZIP. Omit `legacy=True` for a single-track package.

```powershell
.venv\Scripts\python -c "from scripts.release_candidates import collect_mom_tv; from scripts.check_upgrade import verify; collect_mom_tv(verify(), legacy=True)"
```

Publish the verified packages and `SHA256SUMS.txt`. Compare GitHub's SHA-256 digests to the local files. Confirm the release is public, marked latest and points to the reviewed commit. Document any replacements in the release body so existing users know which files changed.

## Before publication

- Review the exact Git diff and file list. Exclude personal settings, private keys, pairing records, browser profiles, logs and generated caches. The old tracked token is obsolete and should stay deleted.
- Test a fresh phone pairing and an upgrade, a host restart, touch mapping, WebRTC fallback and playback on the target TV. Check that a TV-only phone cannot access Windows.
- Preserve both existing Android signing identities and verify each update track. Include both APKs in checksums when distributing a legacy update. Verify Windows signing status and package provenance. Regenerate checksums after any signing or rebuild.
- Publish only the contents intended for each project. Do not upload the entire dist folder. It can contain private local runtime data, earlier versions and development builds.

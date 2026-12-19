# Repository descriptions and release checklist

## LaptopToSmartTV

**GitHub About**

Turn a Windows laptop into a TV media center with an Android remote, Wi-Fi pairing, voice search, touch trackpad, Live Screen and Aethvyr playback.

**Suggested release title**

MOM TV 1.11 — Hands-free YouTube TV and a simpler Android remote

Use [the release body](release-1.11.md) with a new tag `v1.11.0` on the reviewed MOM TV commit. Attach the EXE, APK, Windows runtime source ZIP and checksums. Keep this a test candidate until the signing and device checks below are complete.

## Aethvyr

**GitHub About**

Open-source video player for Chrome and Firefox with HLS, DASH, local playback, subtitle controls, video enhancements and a personal library.

**Suggested release title**

Aethvyr 2.10.6 — Verified Chrome and Firefox packages

Use the Aethvyr repository's `docs/releases/v2.10.6.md` for the release body. The existing remote tag `v2.10.6` points to commit `8b16829`, whose manifest reports 2.10.5. Preserve it. A separate tag such as `v2.10.6-repack.1` can point to the verified 2.10.6 source at `5f135c7`. Attach the two verified ZIPs and their checksum file. Do not describe the unsigned Firefox archive as a signed XPI.

## Assemble candidates

After building both applications and the Aethvyr ZIPs, run `python scripts/package_windows.py` followed by `python scripts/release_candidates.py`. The latter copies only the named files into separate folders under dist/releases and writes SHA-256 checksums. Use a clean destination for each new version. Verify signatures separately.

## Before publication

- Review the exact Git diff and file list. Exclude personal settings, private keys, pairing records, browser profiles, logs and generated caches. The old tracked token is obsolete and should stay deleted.
- Test a fresh phone pairing and an upgrade, a host restart, touch mapping, WebRTC fallback and playback on the target TV. Check that a TV-only phone cannot access Windows.
- Choose the production Android signing identity before distributing upgrades. Verify Windows signing status and package provenance. Regenerate checksums after any signing or rebuild.
- Publish only the contents intended for each project. Do not upload the entire dist folder. It can contain private local runtime data, earlier versions and development builds.

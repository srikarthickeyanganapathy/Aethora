# Signing and recovery

## Android updates

Use PowerShell 7.5 or newer on Windows. The maintainer's two encrypted PKCS#12 files live in `%LOCALAPPDATA%\MOM-TV-Signing`, outside the project, virtual environment and MOM TV runtime data. The matching password files use Windows DPAPI. Keep the original signing identity even though its certificate was named Development. Ordinary builds must never invent a replacement. Do not put any signing key, password or backup in a repository, workflow artifact or issue.

- `./scripts/build_android.ps1 -Unsigned` creates an unsigned review artifact for CI and contributors.
- `./scripts/build_android.ps1 -Name identity-check` verifies the current signature on a local test build. Append `-Track legacy` for the older signing certificate. Neither command publishes anything.
- For a future approved version, increase versionCode beyond the highest published code and update both version names. Run `python scripts/check_upgrade.py` and build both tracks with `-Release`. This switch rejects code 22 or lower. Check each APK with `apksigner verify --verbose --print-certs` against the [public fingerprints](code-signing.md).
- Verify an in-place update on each track with a test phone that is already paired. Check the saved laptop, permissions and reconnect after restarting the Windows host. Do not uninstall or clear app data. A normal update keeps Android preferences and the Keystore alias. Keep the same Windows account, host.pem and phones.json. Expired or revoked pairings still require approval.
- The older build script included a legacy keystore password. Treat historical copies as sensitive. Re-encryption does not revoke the original key. Never distribute the old keystore. If exposure is suspected, stop signing and investigate before planning a platform-supported migration.

## Offline recovery

1. Run `./scripts/backup_android.ps1` from a trusted checkout. Enter a unique passphrase only in the local dialog. A new backup contains current.p12 and legacy.p12. The script reopens both and checks their certificates. Existing directories are never overwritten. For a fresh copy choose a new local directory with `-Folder`.
2. Copy the entire Recovery directory from the signing folder to an encrypted removable drive. Verify both files copied correctly, disconnect the drive and store it securely. Keep the passphrase separately in a password manager. A copy on the same laptop cannot protect against device loss. Never rely on the DPAPI files alone after reinstalling Windows.
3. On a clean Windows profile, run `./scripts/backup_android.ps1 -Restore -Folder 'E:\Recovery'` using the actual folder and passphrase. It verifies both certificates before import and creates new account-bound passwords. Existing identities are never overwritten. Test both signing tracks privately. Restoring a developer's signing key does not restore customer pairing data.

## Windows signing readiness

Review [third-party rights](third-party-notices.md), enforce MFA, agree on reviewer and approver roles, then consult [SignPath Foundation](https://signpath.org/) for eligibility. Describe the Android remote, LAN discovery, input injection, screen capture, Windows power commands and optional startup accurately. Include the public repository, stable download page, build process and privacy policy. Do not claim approval before acceptance.

The manual GitHub workflow generates checksums and provenance for unsigned review artifacts. It does not publish a release. After acceptance, configure a protected `windows-signing` environment with required reviewers and main-only deployment. Set its secret `SIGNPATH_API_TOKEN` and variables `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT`, `SIGNPATH_POLICY`, `SIGNPATH_ARTIFACT` and `SIGNPATH_PUBLISHER` (full expected certificate subject). Configure the trusted GitHub build integration and a policy requiring manual approval. Only then set repository variable `SIGNPATH_ENABLED=true` and explicitly request signing on main.

The optional job signs the outer EXE, validates Authenticode publisher and timestamp and attests the returned file. Confirm the provider's policy for the embedded TouchControls.exe helper before enabling it. The separate local Windows `-Release` path requires an existing trusted certificate and signs both helper and host. Never publish a SignPath build without testing the final package and verifying its signatures. Microsoft reputation prompts may still appear.

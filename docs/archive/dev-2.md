# MOM TV 2.0.0-dev.2

Unpublished development build. The APK uses a new development certificate, so Android cannot install it over the old test build. Removing the old app clears its local pairing. Pair again with the PIN on the TV. The Windows host still needs an approved production signing identity.

## Family setup

Use MOM TV on Android. Match the displayed laptop ID and enter the PIN. Closing the panel requests immediate invalidation. If the laptop loses the connection before receiving the close request, expiration still applies. PINs last at most 90 seconds and the open panel refreshes after 75 seconds. Eight incorrect PINs lock that code. A separate 16-failure limit per minute covers PIN and QR attempts across the host.

Remote Windows access requires the pinned Android connection, explicit phone approval and private or domain-authenticated Windows network profiles. If any connected network is Public, or the profile check fails, MOM TV allows TV controls only. The helper refreshes the policy at most every 20 seconds while an approved session runs. The host disconnects the elevated session when it detects a restricted network. Reconnect after returning to a trusted network. Do not reclassify public Wi-Fi just to enable these controls.

**Speak** accepts direct requests. In **Hands-free**, begin every request with “வணக்கம்” or, in English mode, “Hey TV”. For example, say “வணக்கம் இளையராஜா பாட்டு போடு”, then “வணக்கம் அடுத்தது போடு”. Recognition is local and runs while the phone panel is visible. The greeting reduces accidental activations. It does not identify the speaker. A TV or another person saying the greeting can still trigger a command.

## Changes since preview 1

- Browser ports 8765 and 8766 bind to loopback by default. LAN browser access needs a trusted HTTPS/WSS configuration. Every browser socket needs the exact page origin and host, a valid session and a single-use ticket bound to that cookie and origin. Tickets expire after ten seconds. Android uses its separate pinned TLS channel.
- The historical browser extension no longer forwards page messages. Production loads only Aethvyr 2.10.6. The browser keeps an isolated profile, uses a per-run loopback debugging port by default and avoids proxies for local debugging. Other processes running on the laptop remain a trust boundary.
- The metadata fetcher checks schemes, credentials, ports and DNS answers. Each connection uses a validated address. Redirects go through the same checks. Browser artwork passes through a restricted raster image endpoint with a 512 KiB limit.
- TV-only remotes cannot edit the website catalog, read recent Aethvyr history, open the library, resume a history entry, clear streams or request downloads. Users with physical access to the TV launcher can still manage the catalog.
- Mute acknowledges the toggle request without claiming to know Windows volume state. The HTTP and WebSocket YouTube jobs both use 35 seconds. Next can choose an eligible recommendation when there is no tracked search queue. YouTube can still interrupt playback with ads, prompts or changes to its layout.
- The classifier includes more conversational Tamil and Tanglish examples. Short unclear Tamil requests can be decoded again with different amounts of silence, reusing the acoustic model. The retry is bounded and does not permit arbitrary system commands.

## Building and verification

The manual workflow in `.github/workflows/verify.yml` uses pinned action commits, Python dependencies, the 2.10.6 player source and checked model files. It builds development artifacts, runs local policy tests, generates SHA-256 checksums and requests GitHub provenance. It contains no release or publishing step. The hosted workflow needs access to the pinned player repository and GitHub attestation support. Fresh development signing keys, timestamps and runner images mean binaries can differ between builds.

For future production builds, use `-Release` with the build scripts. Windows requires `MOMTV_WINDOWS_CERT`, the thumbprint of a code-signing certificate with a private key in the current user's certificate store. The script signs and verifies both the helper and host. Android requires `MOMTV_ANDROID_KEYSTORE`, `MOMTV_ANDROID_STORE_PASS` and `MOMTV_ANDROID_CERT_SHA256` with the expected 64 hexadecimal digits. The external keystore must contain one signing key using the store password. Never store these secrets in Git. Keep a protected backup of the production key. See [Android signing](https://developer.android.com/studio/publish/app-signing) and [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations).

Generate checksums after signing. Compare the output of `Get-FileHash -Algorithm SHA256` with the checksum file from a trusted source. A local checksum detects changes but cannot certify the publisher. For attested CI files use `gh attestation verify FILE --repo srikarthickeyanganapathy/LaptopToSmartTV`.

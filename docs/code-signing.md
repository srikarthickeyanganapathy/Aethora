# Code signing policy

## Current status

The published v2.0.0 Windows executable is unsigned. The maintainer has submitted a SignPath application. Approval is pending and no Windows build has been signed. Microsoft Defender and Android Play Protect can still display warnings. Keep security protections enabled. Verify the source of downloads and report unexpected publishers or certificate changes.

The official project is [LaptopToSmartTV](https://github.com/srikarthickeyanganapathy/LaptopToSmartTV). Use its [GitHub Releases](https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases). SHA-256 hashes detect changes to files. Check the origin of the checksum list independently.

The following attribution applies only after acceptance and only to Windows builds signed through the program.

> Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by [SignPath Foundation](https://signpath.org/)

## Android continuity

The app ID is `local.momtv.remote`. Each installation must keep its original signing certificate. Published certificate SHA-256 fingerprints are public identifiers.

| Installed build | Update track | Certificate SHA-256 |
| --- | --- | --- |
| 2.0.0 and beta.1 | Current | `cd1af9d7d0bf3dbd6946347c0ec1d6a856ec0c21a75a4e60a74a4d808f58faff` |
| Checked 1.x builds including 1.6 and 1.8 | Legacy | `0339bd481b0cf0552c0ddf476eb1e05b4e4b459a05a88f4a21e8bdb722e9d74f` |

A future legacy-compatible APK uses a separate `-legacy.apk` filename. If Android reports an incompatible signature, stop. Keep the installed app and data, and obtain a matching update. Do not uninstall to resolve a signature mismatch. Signing changes on Windows do not require clearing phone records.

## Maintainer controls

The repository owner [@srikarthickeyanganapathy](https://github.com/srikarthickeyanganapathy) is the committer, reviewer and signing approver. The owner must review outside contributions, enforce MFA on GitHub and SignPath, and approve signing requests before enabling production signing. No signing service is currently active. Signing keys and recovery material stay outside Git and CI artifacts.

Build only reviewed commits. Verify dependencies, package identity and signatures, then hash final artifacts. Generate attestations for the exact artifacts delivered. Never describe a locally rebuilt package as covered by another build's attestation. A GitHub attestation proves build origin and does not substitute for an OS signature.

See the [privacy policy](privacy.md), [security reporting instructions](../SECURITY.md) and [maintainer instructions](signing-operations.md).

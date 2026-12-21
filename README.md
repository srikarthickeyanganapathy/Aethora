# Aethora

Use an Android phone as the remote for a Windows laptop connected to your TV. Point at a video or highlight it with the D-pad, then say **“இதை போடு”** to play it on supported sites. You can also browse with the trackpad, dictate into a search box or tap the Windows screen directly.

[Website](https://srikarthickeyanganapathy.github.io/LaptopToSmartTV/) · [MIT license](LICENSE) · [Third-party notices](docs/third-party-notices.md) · [Code signing policy](docs/code-signing.md) · [Privacy policy](docs/privacy.md) · [Security](SECURITY.md)

## Download v3.0.0

[Windows EXE][exe] · [Android APK][apk] · [Legacy Android APK](https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases/download/v3.0.0/Aethora-3.0.0-legacy.apk) · [Windows runtime source][source] · [SHA-256 checksums][sums] · [Release notes](docs/release-3.0.0.md)

Windows 10 or 11 on a 64-bit laptop and Android 8 or newer are recommended. The Windows package is unsigned. The Android package uses the development signing key. Check the [release page][release] and compare the downloaded files with the published checksums before installing. The source ZIP contains the Windows runtime. Clone the repository for Android sources, tests and build tools.

[release]: https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases/tag/v3.0.0
[exe]: https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases/download/v3.0.0/Aethora-3.0.0.exe
[apk]: https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases/download/v3.0.0/Aethora-3.0.0.apk
[source]: https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases/download/v3.0.0/Aethora-3.0.0-windows-source.zip
[sums]: https://github.com/srikarthickeyanganapathy/LaptopToSmartTV/releases/download/v3.0.0/SHA256SUMS.txt

## Start here

1. On the laptop, put **Aethora-3.0.0.exe** in a writable folder. Install Brave for the most predictable unpacked extension support. Connect the laptop to the TV and join the same private Wi-Fi as the phone.
2. Install **Aethora-3.0.0.apk** on Android 8 or later.
3. Open the EXE. Choose whether to start at Windows sign-in and whether to allow Windows control for approved phones. Choose **Save and start Aethora**. The host runs in the tray near the clock.
4. Select **Pair Phone** on the TV launcher. For screen control, open **Advanced** and enable **Allow Windows control and Live Screen** before pairing.
5. On Android, select the laptop, compare all four ID groups with the TV and enter the ten-digit code. If the IDs differ, stop. The code expires after 90 seconds.

**Next time**, start the host and open the Android app. Android remembers the laptop for up to 180 days, including after an IP change. The tray remembers the startup and permission choices. See [family setup](docs/operations.md#daily-use) for managing phones.

## Using the phone

| Goal | Where to go |
| --- | --- |
| Browse or watch | **Watch** opens your app grid. **Remote** sends arrows, OK, playback and fullscreen shortcuts. |
| Choose an item that arrows miss | **Laptop → Trackpad** moves the pointer. Tap to click and swipe with two fingers to scroll. |
| Type or speak | Choose **Watch → Speak**, then tap **Done** after speaking. **Hands-free** is optional. **Type → Voice typing** dictates into the focused TV field. Tamil and Tanglish use the default Tamil setting. Switch to English for English speech. **Type** opens keyboard input. [Voice guide](docs/offline-voice.md) |
| Play a laptop video | Choose **Local videos** on the TV or phone, then select the file in the laptop chooser. See [local playback](docs/aethvyr.md#play-a-file-on-the-laptop). |
| Play a detected stream | Start a video, then use **Laptop → Aethvyr → Scan for videos → Play in Aethvyr**. |
| Tap Windows directly | **Watch → Live Screen** lets you select a display and start a landscape preview. Tap, scroll or hold and drag. Use Zoom, Back and Buttons for small Windows controls. Stop the preview when finished. |
| Shut down | Save work, then use **Power → Shut down laptop** on an approved phone. |

The launcher has directional navigation. On external sites, the D-pad sends ordinary keys to the focused page. A website may scroll instead of moving between tiles. The old focus overlay is inactive.

## Voice in Tamil, Tanglish and English

Use **Watch → Speak** and tap **Done** after speaking. Pauses keep your transcript open. **Hands-free** sends after the pause you choose. The phone’s speech service may need internet access. Aethora sends the final text to Windows and downloads no AI models.

| Try saying | What happens |
| --- | --- |
| “இது என்ன ஆப்?” | Identify the current supported app |
| “Hotstar la Pandian Stores podu” | Find the latest episode when available |
| “அடுத்தது போடு” or “முந்தைய எபிசோட் போடு” | Move between videos or episodes in the active app |
| “Volume 50 வை” | Set Windows volume to 50% |

For a custom site, open **TV Home → Settings → Add website**. You can add voice names or teach the phone a phrase. The [voice guide](docs/offline-voice.md) explains automatic Tanglish conversion, website search and dictation. Sites may require login or manual selection. See [tested playback and known limits](docs/compatibility.md).

## Playback and privacy

The Windows package includes **Aethvyr 3.0.0**. No player selection, companion ID or setup script is required. Use the website player for protected or unsupported streams. Live Screen mirrors the selected display, including notifications. Keep the laptop on a private network and never forward its control ports to the internet.

## Guides

- [Pairing, remembered phones, startup and troubleshooting](docs/operations.md)
- [Aethvyr controls and installation](docs/aethvyr.md)
- [Live Screen, gestures and measurements](docs/live-screen.md)
- [Development, source launch, builds, networking and tests](docs/development.md)
- [Compatibility and testing limits](docs/compatibility.md)
- [Touch interface roadmap](docs/roadmap.md)
- [Repository descriptions and release checklist](docs/publishing.md)

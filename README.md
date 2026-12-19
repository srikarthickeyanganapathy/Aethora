# MOM TV

The current [development build](docs/offline-voice.md) is unpublished. Review the new signing and pairing instructions before testing.

Turn a Windows laptop connected to a TV into a remote-controlled media center. Use an Android phone to launch websites, control playback, type, dictate searches and interact with the Windows screen over the local network.

Speech recognition runs on Android or in a supported browser. The Windows app receives final text over the paired connection. Neither build contains or downloads speech or language models. The phone’s speech provider may require internet access.

## Start here

1. On the laptop, put **MOM-TV-2.0.0-dev.5.exe** in a writable folder. Install Brave for the most predictable unpacked extension support. Connect the laptop to the TV and join the same private Wi-Fi as the phone.
2. Install **MOM-TV-2.0.0-dev.5.apk** on Android 8 or later. This build uses the local test signing key.
3. Open the EXE. Choose whether to start at Windows sign-in and whether to allow Windows control for approved phones. Choose **Save and start MOM TV**. The host runs in the tray near the clock.
4. Select **Pair Phone** on the TV launcher. For screen control, open **Advanced** and enable **Allow Windows control and Live Screen** before pairing.
5. On Android, select the laptop, compare all four ID groups with the TV and enter the ten-digit code. If the IDs differ, stop. The code expires after 90 seconds.

**Next time**, start the host and open the Android app. Android remembers the laptop for up to 180 days, including after an IP change. The tray remembers the startup and permission choices. See [family setup](docs/operations.md#daily-use) for managing phones.

## Using the phone

| Goal | Where to go |
| --- | --- |
| Browse or watch | **Watch** opens your app grid. **Remote** sends arrows, OK, playback and fullscreen shortcuts. |
| Choose an item that arrows miss | **Laptop → Trackpad** moves the pointer. Tap to click and swipe with two fingers to scroll. |
| Type or speak | Choose **Watch → Speak** for one request or **Hands-free** for successive requests. Tamil and Tanglish use the default Tamil setting. Switch to English for English speech. **Type** opens keyboard input. [Voice guide](docs/offline-voice.md) |
| Play a laptop video | Choose **Local videos** on the TV or phone, then select the file in the laptop chooser. See [local playback](docs/aethvyr.md#play-a-file-on-the-laptop). |
| Play a detected stream | Start a video, then use **Laptop → Aethvyr → Scan for videos → Play in Aethvyr**. |
| Tap Windows directly | **Watch → Live Screen** lets you select a display and start a landscape preview. Tap, scroll or hold and drag. Use Zoom, Back and Buttons for small Windows controls. Stop the preview when finished. |
| Shut down | Save work, then use **Power → Shut down laptop** on an approved phone. |

The launcher has directional navigation. On external sites, the D-pad sends ordinary keys to the focused page. A website may scroll instead of moving between tiles. The old focus overlay is inactive.

## Playback and privacy

The Windows package includes **Aethvyr 2.10.6 only**. No player selection, companion ID or setup script is required. Use the website player for protected or unsupported streams. Live Screen mirrors the selected display, including notifications. Keep the laptop on a private network and never forward its control ports to the internet.

## Guides

- [Pairing, remembered phones, startup and troubleshooting](docs/operations.md)
- [Aethvyr controls and installation](docs/aethvyr.md)
- [Live Screen, gestures and measurements](docs/live-screen.md)
- [Development, source launch, builds, networking and tests](docs/development.md)
- [Compatibility and testing limits](docs/compatibility.md)
- [Touch interface roadmap](docs/roadmap.md)
- [MOM TV 1.11 release notes](docs/release-1.11.md)
- [Repository descriptions and release checklist](docs/publishing.md)

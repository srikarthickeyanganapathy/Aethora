# MOM TV v2.0.0 — Tamil and Tanglish Voice Control, Hands-Free Playback and Live Screen

**Updated v2.0.0 files** — The Windows build now reports unsupported speed changes on live streams. The tag and runtime source ZIP include the corrected source. The Android APK is unchanged. If you downloaded the first v2.0.0 build, replace the EXE and use the new SHA256SUMS.txt, which covers the EXE, APK and source ZIP.

Point at a video or highlight it with the D-pad, then say **“இதை போடு”**. MOM TV checks the active app and the selected video before acting. You can switch between touch, voice and the remote without repeating the app name for every request.

## Voice control at your pace

- **Watch → Speak** shows your words as the phone recognizes them. Pause between phrases, edit the transcript, and tap **Done** when you're ready. Use **Clear** to start again or **Cancel** to discard the request.
- **Hands-free** is optional. Choose a pause of 2, 4, 7 or 10 seconds after a completed phrase. The microphone stops when you close the panel, leave the app, disconnect or remain idle for 90 seconds.
- **Type → Voice typing** lets you dictate, edit and send text to a focused website field. You can choose whether to press Enter after sending. Dictated words stay as text, even if they sound like a command.
- Enable **Speak replies on laptop** for optional feedback through the Windows system voice.

## Tamil, Tanglish and English

MOM TV separates the app, title and requested action. It converts Tamil titles into Tanglish for search, preserves English words and numbers, and can retry the original Tamil on supported website playback requests. You can teach the phone a familiar name for an app. Unclear requests stay editable instead of opening YouTube automatically.

Speech recognition uses the phone's installed provider or a supported browser. The provider may require internet access. MOM TV sends the final text to the paired laptop and requires no local speech or language model downloads.

## Commands to try

| Say | What MOM TV does |
| --- | --- |
| “இது என்ன ஆப்?” | Identifies the active supported app and available playback information |
| “இதை போடு” or “play that” | Opens the video under the pointer or the current D-pad selection |
| “YouTube la Ilaiyaraaja songs podu” | Searches and starts a result in YouTube TV |
| “Hotstar la Pandian Stores podu” | Opens the matching latest episode when the service exposes it |
| “அடுத்தது போடு” or “முந்தைய எபிசோட் போடு” | Requests the next or previous video or episode in the current app |
| “Pause”, “play”, “rewind 10 seconds”, “speed 1.5” | Controls an accessible player |
| “Volume 50 வை” or “volume 20 kammi pannu” | Sets Windows volume to 50% or lowers it by 20 points |
| “Close all apps” | Returns to TV Home and closes secondary kiosk tabs while leaving personal Windows apps open |
| “Open Aethvyr settings” | Opens player controls on the phone |
| “Shut down laptop” | Requests a separate confirmation tap on a phone approved for Windows access |

## Playback and remote upgrades

- YouTube TV follows the selected card, including when a parked pointer and D-pad focus disagree. Next and previous use available player controls or the search row.
- Hotstar and Netflix gain D-pad navigation for supported media cards. MOM TV reports a detected Hotstar login prompt and distinguishes the active Netflix trailer from background previews.
- Add customer websites from TV Home. Use the visible search field or an optional search path. Episode navigation can use the site's buttons, numbered episodes or the last series list.
- Use the Android remote, trackpad, Desktop and Live Screen to operate the laptop. Windows controls require approval on the laptop. Sleep, restart and shutdown require a separate confirmation tap.
- Aethvyr stays at **2.10.6** with local video selection, stream scanning, player settings and supported voice controls.

## Installation and upgrade

1. Close the existing MOM TV host. Keep your current installers and settings. Run **MOM-TV-2.0.0.exe** from a writable Windows folder.
2. Install **MOM-TV-2.0.0.apk** on Android 8 or later. Android requires a matching signing identity for an in-place update.
3. Connect both devices to the same trusted private network. Select the laptop, verify its ID and pair if prompted.
4. Open **Watch → Speak**. Use Tamil (India) for Tamil or mixed speech and English (India) for English commands.

## Compatibility and verification

Testing used isolated, signed-out Brave profiles and simulated phone transcripts. YouTube TV videos and Netflix public trailers were exercised, including selection by pointer and D-pad. Hotstar reached the selected episode and requested login. Paid playback, physical Android speech recognition and every customer website have not been verified.

Sites control their own sign-in, subscription, caption and playback features. Some embedded players or protected video surfaces require manual controls. A screen preview may be black for protected content.

The locally built Windows executable is unsigned. The APK uses the development signing identity. Verify the supplied **SHA256SUMS.txt** against the files you received. Checksums alone do not establish publisher identity.

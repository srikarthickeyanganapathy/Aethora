# Pairing, access and daily use

1. Start MOM-TV-1.6.exe. Press **Y** to allow approved phones to use Desktop and Live Screen during this run, or **Enter** for TV only.
2. If the phone is already paired for TV only, Windows shows its phone ID. Compare it with the ID under the connection badge in the Android app. Answer **Y** for your phone to save approval. Leave other devices at **N**. Reopen the app without entering another code.
3. For a new phone, open **Pairing** on the TV (press Q). For Desktop and Live Screen, select **Allow Windows control and Live Screen** before pairing.
4. Open the APK on the same private Wi-Fi. Select the laptop and compare all four groups of its ID with the TV before entering the 10 digits. Never enter the code if the ID differs. The digits and browser QR share one use and expire in two minutes. Eight wrong guesses require a fresh code.
5. Reopen the app for automatic reconnection. A pairing lasts 180 days across host restarts and IP changes. To change permissions, press Android Back and select the laptop for a fresh pairing. Stop Live Screen before leaving. Some protected video may appear black.

The phone opens on **Remote**. Start a video before tapping **Fullscreen**. **Apps** launches websites. **Type** lets you type or dictate in English or Hindi, edit the result, and choose a search destination or send text to the selected input. Android uses your installed speech service, which may require internet access. The keyboard mic is also available on supported keyboards.

For **Power → Shut down laptop**, approve Windows access first. Save your work before confirming **Shut down now**. Windows may ask about unsaved files. This ends the remote connection and requires a physical restart.

Open **Laptop** for Trackpad, Desktop and Live Screen. **Desktop** provides a Windows trackpad, Show desktop, Switch app and Files. Tap Show desktop to minimize the kiosk. **Live Screen** opens a display selector. Choose a display and press Start preview. Android expands the entire display in landscape. Tap Exit full screen or Android Back to leave the preview running in the controls. Tap to click, swipe to scroll or hold and move to drag. WebRTC starts first. If video stalls, the app tries Compatibility mode over the existing encrypted connection. You can also select it under Display settings.

The app searches private IPv4 networks on UDP 8767 and verifies the full saved certificate fingerprint over TLS on TCP 8767 before sending the phone credential. The first 16 hex digits identify the host on the TV. Discovery reveals that public ID to nearby devices. If broadcast is blocked, use **Find by IP address**. Allow the EXE on private networks only. Guest isolation, VPNs and firewalls can prevent discovery. Keep these ports off the internet.

Android Keystore holds the key used to derive a separate credential per laptop. The Windows user profile stores the host key and hashed credentials in `%LOCALAPPDATA%\MOM-TV`. Keep that folder private. Android Back → **Forget laptop on this phone** clears the saved ID and removes the device key. If a phone is lost, stop MOM TV, run `.\MOM-TV-1.6.exe --forget-phones` from its folder, and restart. This revokes all Android pairings. A new laptop identity, cleared app data or expired pairing requires the code again.

## Why Windows asks again

The Android credential identifies the phone. A separate switch on the host enables Windows control during this run. Both the saved grant and the host switch must allow access. The console belongs to the running server. Closing it stops the remote.

## Optional startup without questions

First pair at the laptop and verify that the phone has exactly the intended permissions. The following optional Windows command file starts the host with no interactive input. Save it beside the EXE as `Watch-TV.cmd`. The default below allows TV use only.

~~~bat
@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "MOMTV_ALLOW_DESKTOP=0"
set "MOMTV_LIVE_SCREEN=0"
echo. | ".\MOM-TV-1.6.exe"
~~~

The pipe makes standard input noninteractive. For a dedicated family PC, the owner can explicitly change both zeroes to ones to enable already approved phones each time this shortcut is used. This also makes Windows access available for new pairings approved at the TV. Review the paired devices before doing so. No shortcut, automatic sign-in or background service is installed by the release. A shortcut to the command file can be set to run minimized after Windows sign-in. Run the EXE directly to review permissions. Use only one host at a time.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Laptop missing | Connect both devices to the same private Wi-Fi, allow the host on private networks and try manual IP discovery. |
| Repeated pairing | Check the host ID and Windows account. Clearing Android storage or changing the host certificate breaks recognition. Browser sessions expire on host restart. |
| Remote works but Desktop is locked | Check the startup switch and the individual phone grant. |
| Arrows scroll instead of selecting a tile | The website handles the key. Use Trackpad or tap the tile in Live Screen. |
| Video freezes | Try Compatibility mode, then stop and restart preview. Check the selected monitor. Protected video can remain black. |
| No streams | Start playback on the website, then scan again. Use the website if the video remains unavailable. |

# Pairing, access and daily use

1. Place Aethora-3.0.0.exe in a stable writable folder. Start the EXE. The first window lets you choose automatic launch at Windows sign-in and Windows access for approved phones. Both are optional. Click **Save and start Aethora**.
2. For an existing TV-only phone, compare the ID shown under its connection badge with the one listed in the window. Select **Windows + TV** only for the phone you want to approve.
3. For a new phone, open **Pair Phone** on the TV. For Desktop and Live Screen, open **Advanced** and select **Allow Windows control and Live Screen** before pairing.
4. Open the APK on the same private Wi-Fi. Select the laptop and compare all four groups of its ID with the TV before entering the 10 digits. Never enter the code if the ID differs. The PIN expires in 90 seconds. Browser QR is available only with trusted TLS. Remote Desktop and Live Screen require the Android app on a trusted private network. Eight wrong guesses require a fresh code.
5. Reopen the app for automatic reconnection. A pairing lasts 180 days across host restarts and IP changes. To change permissions, press Android Back and select the laptop for a fresh pairing. Stop Live Screen before leaving. Some protected video may appear black.

The phone opens on **Watch**. Choose **Remote** for the D-pad and **TV Home** to return to the TV launcher. Open **More controls** for page navigation, speed and captions. Use **Type** for keyboard searches and **Laptop** for Aethvyr, Trackpad, Desktop and Live Screen. Turn on **Larger text** for bigger labels.

For **Power → Shut down laptop**, approve Windows access first. Voice requests for sleep, restart and shutdown also need a confirmation tap on the phone. Save your work before confirming **Shut down now**. Windows may ask about unsaved files. This ends the remote connection and requires a physical restart.

Open **Laptop** for Trackpad, Desktop and Live Screen. **Desktop** provides a Windows trackpad, Show desktop, Switch app and Files. Tap Show desktop to minimize the kiosk. **Live Screen** opens a display selector. Choose a display and press Start preview. Android expands the entire display in landscape. Tap Exit full screen or Android Back to leave the preview running in the controls. Tap to click, swipe to scroll or hold and move to drag. WebRTC starts first. If video stalls, the app tries Compatibility mode over the existing encrypted connection. You can also select it under Display settings.

The app searches private IPv4 networks on UDP 8767 and verifies the full saved certificate fingerprint over TLS on TCP 8767 before sending the phone credential. The first 16 hex digits identify the host on the TV. Discovery reveals that public ID to nearby devices. If broadcast is blocked, use **Find by IP address**. Allow the EXE on private networks only. Guest isolation, VPNs and firewalls can prevent discovery. Keep these ports off the internet.

Android Keystore holds the key used to derive a separate credential per laptop. The Windows user profile stores the host key and hashed credentials in `%LOCALAPPDATA%\MOM-TV`. Keep that folder private. Android Back from Watch → **Forget laptop on this phone** clears the saved ID and removes the device key. If a phone is lost, stop Aethora, run `.\Aethora-3.0.0.exe --forget-phones` from its folder, and restart. This revokes all Android pairings. A new laptop identity, cleared app data or expired pairing requires the code again.

## Daily use

On a dedicated family laptop, choose **Start Aethora when I sign in to Windows** once. Windows launches this EXE for the current user after sign-in. Keep the EXE in place. If you move it, run the new copy to refresh the saved path. If you prefer manual startup, double-click the EXE. No console answers are needed. The development CMD launcher still uses terminal prompts.

Right-click the Aethora icon near the Windows clock and choose **Settings and phones**. Match the ID, then choose **TV only**, **Windows + TV**, or **Forget phone**. **Save and restart Aethora** restarts the kiosk and drops existing connections so the changes apply. Close any unfinished work in the kiosk first. Choose **Quit Aethora** to end the server and kiosk. Uncheck launch at sign-in and save before removing the app.

The host-wide Windows switch and the individual device grant must both be enabled. Access includes shutdown. Disable it for a shared or unattended computer. The tray saves settings in %LOCALAPPDATA%\MOM-TV\preferences.json. Automatic startup uses the current user's Windows Run entry named Aethora. Revoking an individual device is available in the tray.

## Watch and voice

Choose **Watch → Speak** and grant microphone permission on the phone. Try “Netflix podu”, “சத்தத்தை குறை” or “YouTube la Ilaiyaraaja songs podu”. Tap **Done** to run the request. Unclear phrases stay editable. Use **Type → Voice typing** for dictation. Choose **Local videos** for the file picker or **Laptop** for Windows controls. See the [voice guide](offline-voice.md).

Android Back closes the top dialog, dismisses Buttons, resets zoom or leaves full screen first. From the live panel it stops an active preview, then returns to Watch. From Watch it shows laptop discovery. The Back button inside the preview sends a Windows Back key to the foreground application on the selected display.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Laptop missing | Connect both devices to the same private Wi-Fi, allow the host on private networks and try manual IP discovery. |
| Repeated pairing | Check the host ID and Windows account. Clearing Android storage or changing the host certificate breaks recognition. Browser sessions expire on host restart. |
| Remote works but Desktop is locked | Check Settings and phones in the tray and verify both access switches. |
| Arrows scroll instead of selecting a tile | The website handles the key. Use Trackpad or tap the tile in Live Screen. |
| Video freezes | Try Compatibility mode, then stop and restart preview. Check the selected monitor. Protected video can remain black. |
| No streams | Start playback on the website, then scan again. Use the website if the video remains unavailable. |

## Uninstall

To remove Aethora, disable automatic startup in the tray settings and revoke paired phones. Quit the host from the tray and delete the portable EXE. Only if you want to erase local settings, pairing and browser data, remove the MOM-TV data folder under `%LOCALAPPDATA%` after closing the kiosk. Uninstall the Android app in Android Settings. Leave your normal browser profile alone. Updates do not require these steps.

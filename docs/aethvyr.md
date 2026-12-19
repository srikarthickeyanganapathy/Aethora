# Aethvyr 2.10.6 in MOM TV

## Play a file on the laptop

Choose **Local videos** on the TV shelf, **Watch → Local videos** on Android or **Laptop → Aethvyr → Local videos**. You can also say “open local videos” in Speak. Aethvyr opens its local player and requests a file on the Windows laptop. Select one or more videos and press **Open**. If the chooser was dismissed, use **Open Local File** in the player. Select **Open Folder** there to choose a folder.

The files stay on the laptop. A phone approved for Windows control can operate the file chooser through Live Screen. TV-only pairing can request the chooser but cannot select a Windows path remotely. The browser must support the video and audio codecs. Use **TV Home** to return to the TV launcher.

## Watch a video

1. Open the website on the TV and start its video.
2. On the phone choose **Laptop → Aethvyr → Scan for videos**. Select a stream and tap **Play in Aethvyr**.
3. Use **Remote** for playback shortcuts. Use **Laptop → Trackpad** or **Live Screen** for the player's on-screen menus.
4. Under **Player settings**, change the available defaults. The phone shows settings exposed by this version of the popup. Changes apply to the kiosk profile.

Refresh lists existing detections. Scan requests a new search. If a video changes between scanning and launch, select it again. If a stream cannot open, continue in the website player. Some sites control playback exclusively.

## Phone controls

Open **Laptop → Aethvyr**. Paste a video link, scan for streams, clear detections or reopen a recent video. The library opens on the laptop. Recent titles can be visible on a paired phone. When the website supports native video, choose original, light or enhanced playback and adjust cinema shading. Available playback controls depend on the active session. The phone can request a download or close an active Aethvyr player. Activity shows the statistics reported by the extension. Use the laptop for remaining extension menus and file dialogs.

## How it connects

MOM TV loads the Chromium extension in the kiosk profile. The host opens its popup in a background tab, reads supported settings, and sends the phone opaque stream identifiers. It closes the popup after the request. The 2.10.6 build has no session-control companion API. No companion ID or pairing with the extension is needed. Android still pairs with Windows.

## Source and verification

The EXE includes the player. For source launches, Start-MOM-TV.cmd checks the adjacent playerstreamextension/dist/chrome directory. Alternatively set `MOMTV_AETHVYR_PATH` to a trusted unpacked Chromium build. Other versions are rejected and website playback remains available.

Use Aethvyr commit `5f135c7` for this distribution. Its source manifest reports 2.10.6. The older Git tag named v2.10.6 points to a manifest reporting 2.10.5. Check the manifest before building.

~~~powershell
$env:MOMTV_TEST_AETHVYR = (Resolve-Path ..\playerstreamextension\dist\chrome).Path
New-Item -ItemType Directory -Force build | Out-Null
ffmpeg -f lavfi -i testsrc2=size=640x360:rate=24 -t 5 -c:v libvpx-vp9 build/test-media.webm
$env:MOMTV_TEST_AETHVYR_MEDIA = (Resolve-Path build/test-media.webm).Path
.venv\Scripts\python -m pytest -q tests/test_aethvyr.py
~~~

The example requires FFmpeg. The test uses a temporary browser profile and a local WebM fixture. It checks stream discovery, settings, stale selections and mounting the player. It does not guarantee playback on a commercial service.

# Live Screen

Live Screen uses Windows Graphics Capture to acquire one display and sends it over the approved Android connection or WebRTC. Capture begins only after an approved preview request. Turning on the feature leaves Smart TV, Trackpad and Desktop input available without loading the capture and WebRTC libraries until a preview is started.

## Full screen

Tap **Start preview**. Android turns the phone to landscape when the first frame arrives and fits the entire display without cropping. Black margins are normal when the shapes of the two screens differ. Tap **Exit full screen** or use Android Back to return to the controls while the preview keeps running. Tap **Full screen** to expand again. Tap **Stop** to end capture. In a web browser, tap **Full screen** after starting the preview.

## Touch controls in 1.7

- Tap to click. Swipe to scroll. Hold and move to drag, or enable **Drag** to start dragging immediately. Tap **Zoom**, then tap the small target to enlarge it 2.5× without clicking. Tap again to click. **Fit** restores the full display.
- **Buttons** uses Windows UI Automation on demand to find up to 16 named, visible buttons in the foreground app. It sends labels and the app name to the approved phone. It excludes password controls and checks the window, element, label and position again before tapping. The selection expires after 20 seconds. Apps without accessible buttons still support direct touch.
- **Back** sends the Windows browser Back key on the selected monitor. Support varies by app. **Home** stops capture and opens the phone home screen. **Stop** ends capture. In narrow layouts swipe across the toolbar for additional controls.
- Android can reopen a full-screen preview after a brief connection loss while the app stays in front. This requires the same saved host, a matching display, permission and reconnection within 30 seconds. Leaving the app cancels automatic preview recovery.
- During sustained gestures the WebRTC client can request a lower resolution while keeping a 30 fps capture target. Packet loss and delay can lower it further. Compatibility mode also adjusts resolution. These are targets, not measured performance gains.

## Packaged app

Enable Windows access in the tray settings. Approve a previously TV-only phone by matching its ID on the laptop and phone. Android tries WebRTC first and switches to Compatibility mode if video stalls or negotiation fails. This requests one JPEG at a time over TLS. Select **Display settings → Compatibility mode** to use it immediately. Ordinary unencrypted LAN browsers cannot use the JPEG transport.

Run `Aethora-3.0.0.exe --check-preview` to test three local frames of the primary display without storing or transmitting them. Run the test only when local capture is appropriate.

## Browser and source setup

Install the optional libraries on the Windows laptop.

~~~powershell
python -m pip install -r requirements-live.txt
$env:MOMTV_LIVE_SCREEN = "1"
$env:MOMTV_ALLOW_DESKTOP = "1"
$env:MOMTV_TLS_CERT = "C:\path\to\certificate.pem"
$env:MOMTV_TLS_KEY = "C:\path\to\private-key.pem"
python app.py
~~~

The certificate must be trusted on the phone and laptop. It must cover the LAN IP used by the QR code and the local launcher name, `localhost`. By default LAN previews require HTTPS/WSS. The Android app uses a separate pinned TLS connection. For browsers only, MOMTV_TRUSTED_LAN=1 explicitly opts into HTTP signaling on trusted Wi-Fi. HTTP exposes pairing credentials and commands to interception. A paired browser on loopback can exercise the feature over HTTP for local testing.

1. Open **Pairing** on the TV launcher and select **Allow Windows control and Live Screen**. Scan that QR code with the phone.
2. Open **Live Screen**, select the television display by name and resolution, and tap **Start preview**.
3. Tap an item to click it. Swipe to scroll. To drag, hold briefly before moving, or turn on **Drag**. Two fingers or a mouse wheel also scroll. The zoom slider magnifies the center of the preview. A touch in the letterbox area is ignored.
4. Tap **Stop** or switch modes to end sharing. Backgrounding the page, losing the signaling heartbeat, changing the display layout, or disconnecting the remote releases the drag and closes capture. Reconnect and start a new stream to resume.

Monitor capture requires Windows 10 version 1903 or later. One device can preview one display at a time. Preview is video-only. Protected frames may be blank and secure desktops may prevent capture or injection. WebRTC uses local ICE candidates and DTLS-SRTP. Routed networks, Wi-Fi client isolation, or a Windows Firewall rule that blocks peer UDP can prevent connection. [Windows Graphics Capture monitor interop](https://learn.microsoft.com/en-us/windows/win32/api/windows.graphics.capture.interop/nf-windows-graphics-capture-interop-igraphicscaptureiteminterop-createformonitor) [aiortc WebRTC API](https://aiortc.readthedocs.io/en/stable/api.html)

## Capture and input path

The capture binding selects the monitor using the same Win32 enumeration order as the physical-pixel coordinate map. The session checks the display identity, position and resolution before injecting input. A tap moves and clicks in one Win32 input batch. A drag keeps the mouse button held across absolute positions, with the pointer release scoped to the same monitor.

The capture source holds one pending frame and drops an older frame when a newer one arrives. Resolution and frame-rate profiles cap the longest edge at 1280, 960 or 640 pixels and the sampling rate at 30, 24 or 15 fps. Browser stats can move between profiles, while the WebRTC encoder handles bitrate feedback. Capture uses WGC and D3D11. Frame conversion and encoding use the installed PyAV and aiortc software encoder. A GPU encoding path is outside this implementation.

The WebRTC estimate in the preview uses the browser's reported capture and expected display timestamps when available. It can differ from the time between a tap and the resulting video frame. [Browser frame timing](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)

## Repeat the desktop benchmark

~~~powershell
$env:MOMTV_TEST_LIVE = "1"
# Optional display name or device identifier as shown by Windows.
$env:MOMTV_TEST_DISPLAY = "Living Room TV"
python -m pytest -q -s tests/test_live_screen.py
~~~

Leave the display awake and keep the temporary measurement window unobstructed. The test starts a headless Chromium receiver, uses the authenticated remote UI and real Windows injection, and checks fixture tap and drag coordinates. The probe measures from a browser touch request through Windows input, the fixture's visible color change, WGC capture, WebRTC, and the receiving browser's frame callback. It stores timings and pixel errors, with no screenshots or video recordings. A separate optical phone-to-television measurement includes the phone input hardware, Wi-Fi and the actual panel scanout.

## Recorded results

The final run used the 2560 × 1600 Lenovo DisplayHDR panel and headless Brave on the same Windows laptop. There were 32 baseline taps, with the first four excluded from timing. Baseline taps, the drag endpoint, and the tap at 1.6× preview zoom each landed on the tested physical pixel in this run. Stopping the preview during a drag delivered button release. The full suite passed all 15 tests. The bundled libvpx encoder reported an unused option and continued encoding.

| Same-host browser touch to preview frame | Median | p95 |
| --- | ---: | ---: |
| Interactive benchmark run | 61.1 ms | 98.8 ms |
| Final full-suite run | 79.6 ms | 112.1 ms |

Windows reported one active display. The automated display mapping test covers a simulated television at a negative virtual-desktop origin. An external television and mixed-DPI behavior across physical monitors remain outside the measured runs.

## Measure on an Android phone over Wi-Fi

Set `MOMTV_LIVE_MEASURE=1` before starting the HTTPS host. On Windows, open the test fixture with `python -m scripts.live_phone_fixture --list` to find the display and then `python -m scripts.live_phone_fixture --display DISPLAY_NAME --remote-only` to start the fixture. The optional `--report` path receives a JSON report of physical-pixel mapping errors and the current display's Windows scale.

On the paired phone, open the same display in Live Screen and select **Measure fixture taps**. Tap each crosshair and wait for the red or green background to change before tapping again. After 32 taps, drag from A to B four times. The phone and host report median and p95 tap-release-to-preview time, excluding up to four warm-up taps. The report measures the real browser and LAN path, including capture and decode, through the receiver's expected frame display time. Physical panel scanout and touch-controller delay need an optical measurement.

### Android fixture over Wi-Fi

Android Chrome negotiated WebRTC with the Windows laptop over the local Wi-Fi network and controlled the Lenovo DisplayHDR panel at 2560 × 1600 and 150% Windows scaling. The remote-only fixture recorded 32 taps and four complete drags. The largest observed errors in either physical axis were 70 px for a tap, 43 px at drag start and 54 px at drag end. The measurement includes the tester's finger placement in the scaled preview.

The separate Android timing run recorded 32 taps, including four warm-ups. The 28 measured samples had a median of **137.6 ms** and a p95 of **161.5 ms**. Timing runs from tap release in Android Chrome through Wi-Fi signaling, Windows input, Windows Graphics Capture and WebRTC to the receiving browser's expected frame display time. A phone camera or a photodiode would be needed to include physical panel scanout.

The capture control and status now appear together above the preview. The opt-in `/remote?measure=1` link opens Live Screen and arms the fixture timer after the user starts the preview. Timing checkpoints are sent to the host during the run. The fixture can count only tagged Aethora events so local mouse activity cannot contaminate its report.

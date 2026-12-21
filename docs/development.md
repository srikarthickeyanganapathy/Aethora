# Development and builds

Run commands at the repository root on Windows. The runtime source ZIP is for launching the Windows host. Use the full Git checkout for tests and packaging. Use Python 3.11 or newer on 64-bit Windows.

## Project layout

- `web/` holds the remote and TV launcher served by the Windows host. The Android build bundles the same remote.
- `android/` contains Wi-Fi discovery, TLS pairing and the WebView shell.
- `core/` contains server, authentication, capture, input and kiosk modules.
- `scripts/` contains build tools. Generated files go in `build/` and releases go in `dist/`.
- `tests/` contains maintained tests.

## Start and pair from source

Run these commands from the repository on the Windows laptop connected to the TV.

~~~powershell
python -m pip install -r requirements-live.txt
python app.py
~~~

Use the Android app and open Pair Phone on the TV. See [phone and network setup](operations.md) and the [publishing checklist](publishing.md).

- **Remote** sends ordinary keyboard shortcuts to the focused player or website. Use Trackpad if arrow keys do not move focus.
- **Trackpad** moves the Windows pointer. Bring the Aethora browser to the foreground before clicking, scrolling, or entering text. Tap twice for a Windows double-click. Tap, then hold the second touch to start a drag. Swipe with two fingers, use the right strip or turn on **Scroll mode** for one-finger scrolling. The two-finger tap action, acceleration, precision, sensitivity, and haptics are configurable on the phone.
- **Desktop** works against the foreground Windows application. To approve a device for this mode, set `$env:MOMTV_ALLOW_DESKTOP = "1"` before starting the host and select **Allow Windows control and Live Screen** when generating that phone’s Android PIN. LAN browser sessions are TV-only.
- **Live Screen** previews one selected Windows display and sends tap, drag and scroll input to it. See [Live Screen setup and measurement](live-screen.md).

On a device with a physical keyboard, enable **Forward hardware keyboard** in Trackpad or Desktop mode for key-down, repeat and key-up forwarding. Use the phone’s text composer to insert committed text at the target caret. This supports text produced through the phone keyboard’s input method. Clear or edit the draft on the phone before sending. Use the remote’s edit keys or native shortcuts to edit text that has already been inserted.

## Website verification

The kiosk uses the installed browser’s default user agent on ordinary sites. YouTube TV keeps its TV configuration. If Cloudflare repeats a verification challenge on NetMirror, select **Desktop → Open NetMirror in Windows browser** and complete verification there. This opens the fixed net11.cc address in your Windows default browser, which has its own cookies and history. The kiosk session stays separate. Use Desktop or Live Screen to interact with the regular browser. Verification is controlled by the website.

## Aethvyr playback

The EXE includes only Aethvyr 3.0.0. See [Aethvyr controls](aethvyr.md).

## Network and credentials

The default ports are 8765 for the remote page, 8766 for input WebSockets, and a dynamically selected loopback port for CDP. HTTP and WebSocket ports can be set with `MOMTV_HTTP_PORT` and `MOMTV_WS_PORT`. Android discovery and encrypted control use UDP and TCP 8767.

For encrypted transport, set `MOMTV_TLS_CERT` and `MOMTV_TLS_KEY` to PEM files before launch. The certificate must be trusted by the laptop and phone and cover the LAN IP in the QR code and the local launcher name `localhost`. The host then serves HTTPS and WSS and marks device cookies Secure. HTTP and WS without TLS bind to loopback only. Keep these ports off the public internet.

The old shared token is no longer accepted or loaded from disk. Never reuse legacy credentials from Git history.

## Input protocol and tests

The host issues a new connection ID in the authenticated WebSocket welcome. A command carries `cmd`, `session_id`, an increasing `seq` starting at one, and the ID `session_id:seq`. Acknowledgements carry the command identity, the result or structured error, and `host_ms`. Commands from a closed connection cannot be replayed. Pointer updates accumulate within the active connection and are flushed before position-dependent discrete actions. Mode changes, cancellation and disconnects release input held by the remote.

Aethora sends browser key events to the focused website. Aethvyr settings and stream selection use the extension popup in a background tab.

~~~powershell
python -m pip install pytest
python -m pytest -q
python -m tests.benchmark_input 1000
~~~

Set `MOMTV_TEST_BROWSER` if Brave or Edge is not installed at the usual path. Chromium integration tests start a headless browser with a temporary profile. See the [verification matrix and benchmark scope](compatibility.md).

Build the Windows source distribution with `python scripts/package_windows.py`. The ZIP contains the runtime and installation instructions. Device sessions, browser profile data, and TLS keys are excluded.

## Build Windows

Use a clean virtual environment. Place the Aethvyr checkout next to this repository as `playerstreamextension`, or set `MOMTV_PLAYER_SOURCE` to its folder. It must contain LICENSE and dist/aethvyr-chrome-3.0.0.zip. Follow the [player guide](aethvyr.md) to verify the version.

~~~powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-live.txt pyinstaller pytest
.\scripts\build_windows.ps1
.venv\Scripts\python scripts/package_windows.py
~~~

The build uses an isolated staging folder, preserves the unpacked extension ID and runs the host's `--check` smoke test. Only the selected player folder is packaged. The EXE runs without a console. The source launcher keeps console diagnostics. The Windows build also compiles the read-only UI Automation helper using the installed 64-bit .NET Framework compiler. Run scripts/build_controls.ps1 for source-mode Buttons.

## Build Android

Place JDK 17, Android platform 35 and Build Tools 35 under .venv/android as jdk-*, android-35 and android-15 respectively. Run `.\scripts\build_android.ps1`. The build compiles Remote.java, packages the web assets, aligns the APK and verifies its signature.

Use PowerShell 7.5 or newer. Contributors can build with `-Unsigned`. Maintainers use protected signing identities outside the checkout and verify the [Android update tracks](signing-operations.md). Missing keys stop a signed build. The repository workflow creates unsigned review builds by default.

## Repository hygiene

Keep build output, profiles, phone data, private keys, logs and local app lists out of Git. The legacy mom-tv-extension folder remains a historical browser fixture for navigation tests. It is not loaded by the production host. Local scratch files are ignored. Historical diagnostics remain in Git history.

## Voice control

Android uses the installed speech recognition service. The browser fallback uses Web Speech. Neither build downloads or loads models. The [voice guide](offline-voice.md) explains the transcript format and app search rules. Run `python -m pytest tests/test_voice.py` for router tests. Test microphone permission, cancellation, language changes, backgrounding and repeated recognition on a physical phone before publishing.

## YouTube TV integration check

Set `MOMTV_TEST_YOUTUBE=1` to include the online playback test. It sends two public music queries to YouTube TV in a muted temporary browser profile. It checks fullscreen video playback, a change of video after Next and a fresh English request after a Tamil title. Consent screens, network filtering or service changes may interrupt the test. Leave the variable unset for local-only tests.

## Voice regression checks

The phone sends text and an optional app ID. `core/voice_intents.py` matches words against the current catalog, `core/voice_context.py` resolves short-lived references, and `core/ws_controller.py` dispatches through the existing remote handlers. Customer URLs come from the laptop catalog. The voice reference handler reads the selected tile, site, playback status and short player title only when needed.

Run `python -m pytest tests/test_voice.py` for routing, Tamil transliteration, customer aliases and context expiry. Set `MOMTV_TEST_APP_LAUNCH=1` to enable the additional browser smoke test. It visits five public streaming sites using an isolated profile and checks the destination host. It does not sign in or test subscription playback.

## Site playback tests

Run `python -m pytest tests/test_browser.py::test_customer_series_playback` to exercise search-only and playback in a local Brave fixture. Set `MOMTV_TEST_HOTSTAR=1` to opt into `tests/test_browser.py::test_hotstar_latest_episode`. It checks the public watch URL in a temporary browser profile. A sign-in wall is an expected navigation outcome and does not verify video playback. The page inspection script is packaged from `core/site_player.js`. Keep the interaction on the configured origin and send only the query and fixed action options.

Set `MOMTV_TEST_SELECTION=1` for isolated live tests of the Tamil selection command on Netflix public trailers and Hotstar episode links. `MOMTV_TEST_YOUTUBE=1` also tests a pointer and a different D-pad highlight on YouTube TV. The tests use public pages and never enter credentials.

## Project website

The static site lives in `site/`. Preview it with `python -m http.server 8080 --bind 127.0.0.1 --directory site`. Check the download links against the published release. GitHub Pages serves only the root of `gh-pages`. After merging website changes to main, publish the site with `git subtree push --prefix=site origin gh-pages`. Keep private applications and credentials outside this directory.

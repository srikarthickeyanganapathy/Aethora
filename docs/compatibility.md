# Aethora compatibility and performance

## Verification matrix

The v2.0.0 checks used isolated Brave profiles and simulated phone transcripts. The full run passed 158 tests with one interactive desktop capture test skipped. Physical microphone accuracy, protected playback and accessible captions depend on the device and service.

| Target | Smart TV | Trackpad / desktop |
| --- | --- | --- |
| Local HTML fixture with buttons, nested scrolling, modal, input controls, Shadow DOM and an iframe | Automated Brave coverage for trusted player and navigation keys, browser dialogs, Unicode entry, wheel scrolling and reload. Test runs with CDP alone and with the historical test extension. The separate Aethvyr fixture loads the bundled player alone. | Controller tests cover mouse buttons, drag ownership and cleanup, both wheel axes, fractional movement and display coordinate transforms. Actual television response requires a physical test. |
| YouTube TV | Public music results opened from both pointer and D-pad selection. Playback, next, previous, speed, seeking and fullscreen exercised in Brave. | Physical TV test pending. |
| Netflix | Public trailers played by pointer and D-pad. Background previews are excluded. | Paid titles and signed-in profiles unverified. |
| JioHotstar | The selected Pandian Stores episode opened and prompted for login. | Subscription playback unverified. |
| Other streaming services | Launch and support for player controls vary. | Check each site after signing in. |
| Generic video and custom players | The remote sends native player shortcuts. Protected, custom or cross-origin players can expose fewer controls. | Pending seek, slider and fullscreen tests on representative players. |
| React, Angular and Vue | Pending testing on framework-specific applications. | Pending framework-specific and physical-device tests. |
| Infinite scrolling, dialogs, dropdowns, carousels and nested scroll regions | Modal and dynamic fixture coverage is partial. Dropdowns, infinite feeds and complex carousels remain open test cases. | Pending drag, text selection and multi-axis scrolling on real devices. |

The browser directs keyboard input to its current focus. Use Tab or the trackpad to focus a specific player. Use Trackpad to interact with content inside a frame. Fullscreen, caption tracks, and playback speed depend on the player and browser. Windows may reject injection into elevated windows, secure desktops, or a locked session.

For a TV acceptance run, test Smart TV and Trackpad independently at browser zoom 80%, 100%, and 150%, Windows scale 100%, 125%, and 150%, and television resolutions 1080p and 4K. Repeat with the television to the left of the laptop so its virtual-desktop X coordinate is negative. Record rapid presses, one- and two-finger taps, diagonal scrolling, seek-bar drag, selection, backgrounding during a drag, a Wi-Fi interruption and a browser restart. Use a phone and TV in addition to the deterministic [browser fixture](../tests/fixtures/interaction.html).

## Historical measurements before version 1.5

Windows loopback with Python 3.14, 1,000 authenticated WebSocket ping commands after 40 warm-up commands.

| Metric | Median | 95th percentile |
| --- | ---: | ---: |
| WebSocket round trip including acknowledgement | 0.072 ms | 0.076 ms |
| Host command dispatch reported in the acknowledgement | 0.003 ms | 0.003 ms |
| Headless Brave D-pad dispatch, CDP-injected engine | 0.337 ms | 0.579 ms |
| Headless Brave D-pad dispatch, extension engine | 0.274 ms | 0.340 ms |

Each browser row used 100 alternating D-pad operations on the local fixture at 125% CSS zoom and 150% emulated device scale. It measures the host-to-browser dispatch call from start to acknowledgement.

The ping benchmark exercises framing, authentication, sequence validation and acknowledgements. It excludes pointer injection, browser rendering, a phone’s Wi-Fi link and the television panel. There is no comparable pre-change measurement. The 50 ms LAN median, 20 ms host input time and 60 Hz pointer targets remain physical acceptance tests. Use phone-side send-to-ACK timing for network measurements and a high-frame-rate camera containing both screens for input-to-display timing.

## Optional live capture

[Live Screen setup and measurement](live-screen.md) covers monitor capture, touch mapping, and the interactive Windows benchmark.

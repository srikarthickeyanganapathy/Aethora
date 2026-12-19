# MOM TV preview review

This historical report describes preview 1. See [the development update](dev-2.md) for remediation and residual risks. This was a local source review and functional test pass. No penetration test or signing audit was performed.

## Security and privacy

1. **Browser pairing can use plaintext on the LAN.** In core/config.py the default HTTP scheme depends on MOMTV_TLS_CERT. The HTTP and WebSocket listeners bind to all interfaces. The browser session cookie can last 30 days. Without TLS, browser control traffic lacks transport confidentiality. The native Android channel uses separate TLS and certificate pinning. See the [OWASP session guidance](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).
2. **Closing Pair Phone leaves an unused code valid.** In web/tv.html the close handler stops the timer and hides the panel. It does not revoke the PIN in core/auth.py. An issued code can still carry the Windows permission selected when it was generated until redemption, replacement, the attempt limit or the two-minute expiry.
3. **TV-only pairing includes sensitive player and catalog operations.** In core/ws_controller.py the Aethvyr dispatch branch accepts paired clients without a Windows access check. The popup can return up to 15 unfinished titles and accepts download and clear requests. The custom-app POST and DELETE handlers in core/http_server.py also accept a paired browser session. Decide which operations should be available to a guest.
4. **Test signing only.** scripts/build_android.ps1 uses a fixed password for the local signing keystore. The Windows build is unsigned. Keep the keystore private and use a production signing process for distribution. See [Android app signing](https://developer.android.com/studio/publish/app-signing).

## Functional issues

- **Mute can show the wrong state.** web/tv.html flips a local flag when sending a mute command. It does not read Windows mute state, so a phone or keyboard change can leave the TV label reversed.
- **Two search time limits.** core/http_server.py cancels its HTTP command after 20 seconds. core/ws_controller.py allows 35 seconds for the asynchronous YouTube job. The same slow TV startup can time out earlier on the HTTP path.
- **Next depends on the YouTube results row.** core/youtube_tv.py cannot reliably advance a video started outside that row. Account prompts and layout changes can interrupt selection.
- **Speech is fallible.** A short command can be mistranscribed. Hands-free mode has no speaker identification. In a synthetic development set, two of ten Tamil Next clips were ignored. Do not infer household accuracy from these clips.

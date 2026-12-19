# MOM TV 1.9 — Tamil-first voice and hands-free TV controls

Quit the previous Windows tray app and update both devices. From **Home → Speak**, allow microphone access and say “சத்தம் கொஞ்சம் குறை” or “Netflix போடு”. The default mixed mode tries Tamil first and can fall back to English. Choose **Hands-free · 1 min** to give several short TV commands, starting each one with “வணக்கம்”.

The phone sends speech clips to the paired laptop for offline processing. The hands-free option requires the app to stay visible and turns off after a minute. Other people and TV audio can trigger a command. The [voice guide](../offline-voice.md) covers supported actions and testing limitations.

This build includes the Tamil decoder, Whisper, MiniLM and Aethvyr 2.10.6. The extra weights increase the size and startup time of the EXE. The Windows build is unsigned and the Android build uses the local test signing key. Testing with a physical phone and real family voices remains outstanding.

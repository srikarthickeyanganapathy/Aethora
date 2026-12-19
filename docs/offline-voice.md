# Voice control in MOM TV dev.5

Install the matching dev.5 APK and Windows EXE. No separate voice folder, accounts or model installation are required by MOM TV.

## Speaking

1. Open **Watch → Speak** and allow the phone microphone. Tamil (India) is the default for Tamil and Tanglish. Switch to English (India) for English requests. The phone remembers this choice.
2. Say one request. The final transcript runs immediately and a short notification shows the text and requested action. There is no review step.
3. For repeated commands use **Watch → Hands-free**. Wait for Listening between requests. Close the panel to stop. It also stops when the app is hidden, the connection closes or 90 seconds pass without a transcript.

| What you say | Requested action |
| --- | --- |
| சத்தத்தை கொஞ்சம் குறை, sathatha kura | Volume down |
| sound a yethu | Volume up |
| sound off | Toggle mute |
| Netflix podu | Open Netflix |
| Hotstar la Pandian Stores podu | Search in JioHotstar |
| Ilaiyaraaja songs podu | Search and play on YouTube TV |
| அடுத்தது போடு | Next YouTube video |
| தமிழ் செய்திகள் | Search on YouTube TV |

Android uses its installed speech service. Web recognition requires a supported browser, microphone permission and a secure context such as HTTPS. The provider can use the internet and may process audio remotely. Tamil and English recognition quality depends on that service. The laptop does no speech recognition.

**Privacy** — Nearby voices can trigger actions. Unknown phrases automatically become YouTube TV searches. Do not speak sensitive information. The console logs raw and normalized transcripts, the intent and the command when running from source. The windowed EXE has no console. MOM TV does not store microphone recordings.

## Routing

The client sends a single authenticated `voice_text` command with a `text` field. See [the rules](../core/voice_intents.py) and [the dispatch code](../core/ws_controller.py). No model files or download step are used. TV controls are restricted to ordinary media and navigation actions. Live Screen, OS access and power stay on the remote.

Custom entries in apps.json can include an **aliases** array and a relative **search_path** with a **{query}** placeholder. For example, add `"aliases": ["படங்கள்", "my films"], "search_path": "/find?title={query}"` to an existing website entry. Without a template MOM TV tries the site’s /search?q= endpoint. Website search routes, login and consent prompts vary. If a search fails, use **Type** on the remote.

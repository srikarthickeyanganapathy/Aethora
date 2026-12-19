# MOM TV 2.0.0-dev.3

Local development build only. Quit the previous tray app before starting the new EXE. Install the matching Android APK. This build reuses the dev.2 test certificate. Older builds signed with another key require a fresh Android install and pairing.

## Talk to the TV

Choose **Watch → Hands-free** and allow microphone access. Keep the panel visible. Speak when it says Listening. The phone waits for each answer before recording again.

* “யூடியூப் ஓபன் பண்ணு” opens YouTube TV.
* “இளையராஜா பாட்டு போடு” requests a song on YouTube TV. After it starts, say “அடுத்தது போடு”.
* “இப்ப என்ன ஓடுது?” displays the supported app and available playback state. On TV Home it can identify the highlighted built-in app. “இதை திற” opens that selection. This uses the kiosk page and video state. It cannot see arbitrary Windows screens, identify films by image or dismiss sign-in prompts.
* “கேட்பதை நிறுத்து” or “stop listening” ends the session. Closing or hiding the panel also stops it. Nearby speech can trigger actions until it stops. The session expires after 90 seconds without an accepted command.

## Model choices

The base EXE includes AI4Bharat IndicConformer 600M for Tamil and Whisper Small 244M for English. Mixed mode starts with Tamil. A separate multilingual MiniLM text encoder and classifier map speech to supported actions. We fitted 476 text examples across 41 labels, including help and unknown requests. We did not retrain speech models or use family recordings.

The optional Windows ZIP includes [Whisper Large-v3 INT8](https://huggingface.co/ellisd/faster-whisper-large-v3-int8) with 1.55 billion parameters. Extract the full ZIP and leave MOM-TV-Voice beside the EXE. This enables an extra mixed-language attempt when the first result is unclear and Windows reports at least 4,000 MiB free. The phone shows when it runs. English-only mode still uses Small. Move MOM-TV-Voice away and restart to disable the extra attempt.

On four local synthetic clips, the assistant selected volume down, Netflix, next and YouTube playback. The worker peaked near 1,202 MiB on the Tamil request and 3,478 MiB during the larger retry. Model switches can take several seconds. This small tuning check cannot predict accuracy for your family or the effect on simultaneous playback.

## Desktop and Live Screen

Use the Android app on the same trusted home network. If Windows reports Public for any connected network, Windows control is blocked. Only on a trusted home network, open **Settings → Network & internet → Wi-Fi → connected network → Network profile type → Private**.

In the MOM TV tray menu choose **Settings and phones**, enable **Allow Windows control for approved phones**, set the matching phone to **Windows + TV** and choose **Save and restart MOM TV**. For first pairing use **Pair Phone → Advanced → Allow Windows control and Live Screen**, verify the laptop ID and enter the TV code on Android.

Reconnect and open **Laptop → Desktop** for the trackpad or **Laptop → Live Screen** to select a display and start the preview. Keep the laptop unlocked. See [voice controls](../offline-voice.md) and [operations](../operations.md).

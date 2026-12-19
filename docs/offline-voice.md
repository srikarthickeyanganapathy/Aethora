# Speak to MOM TV

Quit the previous Windows host from the tray. Start the 1.11 EXE and install the matching APK. Keep the paired phone and laptop on the same private Wi-Fi. The EXE includes the models. No voice account or separate model installer is needed.

1. On the phone choose **Watch → Speak** and allow microphone access. If asked to retry, tap **Tap to speak**.
2. Say one request, then pause or tap to finish. Each recording lasts up to seven seconds. The first request after a break may take a few seconds.
3. Start with **தமிழ் + English** for mixed speech. If it guesses the wrong language, choose **தமிழ்** or **English** while listening. The phone remembers the choice.
4. Familiar commands and clear YouTube searches run immediately. If recognition is uncertain, review the suggested action before confirming. Tap the microphone to say it again, edit the words and tap **Understand**, or close the panel to cancel.

| What you want | Try saying |
| --- | --- |
| Open a service | “Netflix போடு” or “Can you switch to YouTube?” |
| Play by title | “இளையராஜா பாடல்கள் போடு”, “தமிழ் செய்திகள்” or “play Master on YouTube” |
| Choose a laptop file | “Open local videos” |
| Find music | “YouTube la Tamil songs podu” |
| Adjust volume | “சத்தம் கொஞ்சம் குறை”, “volume konjam kammi pannu” or “turn it up a bit” |
| Control playback | “pause this movie”, “play பண்ணு” or “கொஞ்சம் rewind பண்ணு” |
| Make the video larger | “பெருசா காட்டு” |
| See Windows | “show me the laptop screen” |
| Navigate Windows | “files open பண்ணு”, “app மாத்து” or “scroll down” |

Windows shortcuts and Live Screen require the existing Windows approval for the phone. During a preview, tap the target window on the shared display first. Scrolling there uses Page Up and Page Down. Playback depends on the foreground browser and website. Mute and subtitles are toggles. File Explorer opens the standard Windows view. Voice cannot run arbitrary programs, purchase items, change permissions, or shut down Windows.

## Hands-free TV control

Open **Watch → Hands-free** and allow microphone access. Keep the app visible. Wait until listening resumes between commands. You can omit “வணக்கம்”. For fully English commands choose **English** in Speak before starting hands-free. The default hands-free decoder favors Tamil and familiar English words spoken in Tamil.

1. Say “இளையராஜா பாட்டு போடு”. MOM TV opens the YouTube TV search screen, types the title and opens the first regular video it recognizes in the results row in fullscreen.
2. After playback starts, say “அடுத்தது போடு” or “அடுத்த பாட்டு போடு”. The TV returns to the row and moves to the next eligible video. This needs the YouTube TV results row from the previous request.
3. Say “சத்தம் குறை” to lower volume. To browse without autoplay, say “தமிழ் பாடல்கள் தேடு” or use Type.
4. Tap **Stop hands-free**, close the panel or leave the app. You can also say “கேட்பதை நிறுத்து” or “stop listening” in the selected language.

Anyone nearby or TV audio can trigger a command while the panel listens. The phone sends short clips to the paired laptop. Avoid speaking private details. Uncertain commands and Windows shortcuts are ignored in hands-free mode. It cannot complete sign-in, consent or account prompts. If YouTube shows a blocking prompt, resolve it on the TV. Site layout, ads, regional settings and language can affect selection.

## When words come out wrong

Try speaking close to the phone and lowering TV volume. For a mostly Tamil phrase with an English app name, try Tamil mode. The command interpreter accepts Tamil script and some Romanized phrases. Synthetic Tamil recordings produced several transcription errors in testing. Real family voices and code switching still need testing. If recognition fails, enter the words directly or use the remote buttons.

**Speak** sends microphone samples to the paired laptop through the app connection. MOM TV processes audio in memory and does not save recordings. Closing the panel or leaving the app discards late answers. YouTube receives the recognized search words automatically when you ask to play or search for a title. Speech recognition works offline. Streaming and online searches require internet access.

## How it runs

Mixed mode tries [AI4Bharat IndicConformer](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual) first with a [quantized Tamil CTC decoding path](https://huggingface.co/manasdutta04/indic-conformer-600m-multilingual-onnx/tree/93912cbd2a0e7e82a695763ca54edb18c3ece917). A direct match skips both other models. Tamil mode always uses this decoder. English mode and unresolved mixed requests use the existing Whisper path.

[Whisper Small](https://huggingface.co/Systran/faster-whisper-small/tree/536b0662742c02347bc0e980a01041f333bce120) transcribes speech on CPU with INT8 computation. Common phrases take a direct path. For unfamiliar phrasing a quantized [multilingual MiniLM encoder](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/e8f8c211226b894fcb81acc59f3b34ba3efd5f42) compares the words with examples of supported commands. Close ties are rejected. Semantic suggestions and low-confidence speech matches need confirmation. See the [license notices](voice-licenses/).

A single below-normal-priority process handles one request at a time. Speech uses one thread on systems with fewer than six logical processors and two otherwise. The encoder uses one CPU thread by default. The worker exits after 90 seconds idle. To test DirectML for the encoder, set MOMTV_VOICE_DML_DEVICE to the local adapter index before launching the host. Remove it to return to CPU. Adapter numbers vary across laptops.

## Recognition check

For 1.11, a development set of 15 synthetic clips produced five play actions from five song requests and seven Next actions from ten short requests. Three short requests produced no action. These phrases were used for tuning. The results do not predict accuracy in a room with TV audio.

Using the same first 12 synthetic Tamil and Tanglish clips, version 1.8 identified 3 intended actions. Version 1.9 identified 11, including 3 requiring confirmation. On a further eight requests used for tuning, four worked immediately and four needed a confirmation tap. One negative request and one unrelated sentence produced no action. All ten synthetic English clips returned their intended action. This counts intended commands, not exact transcripts. Four of six additional synthetic requests starting with “வணக்கம் டிவி” worked. These are development examples, not an independent accuracy estimate. The [MMS Tamil speech synthesizer](https://huggingface.co/naklitechie/mms-tts-ta-ONNX) was used only for local testing and is excluded from the release.

## 1.9 playback test

A Core Ultra 9 275HX decoded 1080p30 video while encoding and decoding a 720p VP8 preview. Each trial lasted eight seconds. The Tamil test used “சத்தம் கொஞ்சம் குறை” four times in mixed mode. All 240 preview frames met the 33 ms deadline with and without voice. The 95th percentile of frame processing time went from 9.73 ms to 10.70 ms. First inference including worker startup took 2.39 s. Later commands took 106–107 ms. In a separate run, English fallback for captions took 4.17 s initially and 310–313 ms subsequently, with no missed frames.

These figures describe local computation with synthetic inputs. They exclude microphone recording, Windows capture, network transfer, website rendering and phone display. Run `python scripts/benchmark_voice.py video.mp4 quieter.wav` with a 1080p30 clip and a local mono 16 kHz PCM16 WAV for comparison.

## Earlier 1.8 playback test

On a Core Ultra 9 275HX, each eight-second run decoded 1080p video and encoded and decoded a synthetic 720p VP8 preview at 30 fps. Four synthetic English requests asked for captions. All four runs delivered 240 of 240 frames within the 33 ms frame budget.

| Encoder | Baseline p95 | With voice p95 | First request | Later requests |
| --- | --- | --- | --- | --- |
| CPU | 8.92 ms | 9.12 ms | 2.23 s | 249–265 ms |
| Intel graphics via DirectML | 8.98 ms | 9.53 ms | 4.32 s | 334–721 ms |

These times measure local processing. Wi-Fi, physical display capture, microphone recording and Android rendering are outside the test. Lower-power laptops may take longer. Reproduce with `python scripts/benchmark_voice.py video.mp4 captions.wav` using a 1080p30 clip and a mono 16 kHz 16-bit PCM recording.

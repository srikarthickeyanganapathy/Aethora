# MOM TV 2.0.0 preview 1

This is a local evaluation build. The stable 2.0.0 release is pending family testing. Exit the previous Windows tray app, run the preview EXE, then update the APK on the same phone. The APK has a higher Android version code. Installing an older build may require uninstalling the preview and pairing again.

## Try the assistant

Use **Watch → Speak** to give one request or type it. Choose **Hands-free** for repeated foreground commands. The default hands-free mode prioritizes Tamil. For English, choose English in Speak before starting hands-free. Close the panel to stop. Voices nearby and audio from the TV can trigger actions.

| Try saying | Expected response |
| --- | --- |
| “என்னால் கேட்க முடியவில்லை” | Raise the volume |
| “இன்னும் கொஞ்சம்” | Repeat a recent volume, seek, next or scroll action within 45 seconds |
| “இளையராஜா பாட்டு போடு” | Play a YouTube TV result |
| “அடுத்த பாட்டு போடுங்க” | Move to the next eligible result |
| “Could you bring up subtitles?” | Send the caption shortcut to the active player |
| “How do I play my own files?” | Show instructions for local video |
| “Open Aethvyr” | Open the phone's player controls in Speak mode |
| “Show the laptop screen” | Ask before opening Live Screen, subject to Windows approval |

**Speak** can also open the keyboard, Trackpad, Remote, larger text and the power menu. Voice does not execute a shutdown. Hands-free omits Windows shortcuts, power options and navigation into advanced phone screens. Help answers are displayed in English. When the model needs clarification, use Speak and review the transcript. Actual websites determine which playback keys work.

## How it works

The phone displays elapsed time and recognition stages, including the tentative transcript when available. The number is actual elapsed processing time, not an estimate. Recognition and action selection run on the laptop. Online playback sends the title to the selected service. No cloud language model is used.

A quantized multilingual MiniLM encoder, character overlap and a trained kernel ridge classifier rank actions and help topics. The model can abstain. App names and titles are extracted from the request. The execution layer accepts named actions and retains the existing permission requirements. Answers come from the included MOM TV guide. It cannot reason over arbitrary Windows programs or see every website's state.

The worker keeps one speech recognizer alongside the classifier, checks available Windows memory and exits after 45 idle seconds. On this development laptop, a short Tamil recording took about 3 seconds cold and 105–107 ms warm during the synthetic video benchmark. Both runs delivered 240 of 240 preview frames within the frame budget. The standalone recognition process peaked at roughly 1.2 GiB across the Tamil and English tests. Test results depend on hardware, load and audio.

## Before releasing

Test real Tamil, English and mixed speech on the intended phone with the TV playing. Check denied microphone access, app backgrounding, reconnection and a full-length film on the lowest-memory laptop you intend to support. Review the [open findings](review-2.0.md) before distributing.

## Artwork

The original app icons come from the publisher listings for [YouTube](https://apps.apple.com/in/app/id544007664), [JioHotstar](https://apps.apple.com/in/app/id934459219), [Airtel Xstream Play](https://apps.apple.com/in/app/id1000556753), [ZEE5](https://apps.apple.com/in/app/id743691886) and [Netflix](https://apps.apple.com/in/app/id363590051). NetMirror uses its [site favicon](https://net11.cc/favicon.ico). Local videos uses the bundled Aethvyr icon. The seven local files total 59,211 bytes. Confirm redistribution rights before public release.

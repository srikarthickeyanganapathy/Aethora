# Touch-first Windows control

These are proposals for a future version. MOM TV 1.6 mirrors one display and translates touch into pointer and scroll actions.

## Start with the tasks people repeat

Give the phone a simple home page with large buttons for **Watch**, **Search**, **Continue**, **Volume** and **Go back**. Show familiar app names. Keep a permanent **Home** action that returns to a known screen. Start with the existing launcher and shortcuts, leaving the Windows desktop available under **See laptop**.

For example, someone choosing a film could tap **Watch**, select a service and dictate a title. Show the text before sending it to the selected search field. Keep playback on the TV. Use the preview only when a site needs direct interaction.

## Make small targets easier to touch

1. Add an optional magnified view around the finger. Keep the same point under the finger when zooming. Convert taps through the crop, letterbox and monitor offsets once.
2. Separate one-finger scrolling from dragging. Give drag mode a clear indicator and release held input on interruption. Provide large Back, keyboard and Stop sharing controls.
3. For supported desktop apps, experiment with Windows UI Automation to expose named buttons as large Android controls. Show the app name before acting. Exclude password fields and sensitive windows. Fall back to the direct preview when a control is ambiguous.
4. Prefer fresh frames over queued frames. Measure capture, encode, transfer, decode and display separately. Reduce resolution before adding delay. Increase quality when the view is still. Check that touch coordinates stay correct during resolution changes.

Use the [existing measurement fixture](live-screen.md) on the same laptop, phone and Wi-Fi before and after each change. Record median and p95 response time, missed taps, accidental drags and recovery after Wi-Fi loss. Test Windows scaling and secondary displays. Ask a family member to start a movie, find captions and return home unaided.

## Optional local language model

Start with a small command vocabulary for frequent phrases. Map “go back”, “pause” and “show the laptop” directly to existing actions. Keep scrolling, touch and video outside the model.

For less predictable phrasing, benchmark a quantized 0.5–1.5 billion parameter instruction model on CPU first. Try integrated GPU acceleration only if the device supports it and frame delivery holds up. Load on demand and release memory when idle. Compare recognition accuracy, time to first action, RAM, CPU and preview latency with the rules-only baseline. No hardware performance is claimed yet.

The model should propose one allowed action and typed arguments. The host should validate the active app, device permissions and arguments. Ask for clarification on ambiguous requests. Never accept model-generated shell commands, scripts or arbitrary URLs. Keep permissions, pairing, shutdown, purchases and account changes outside model control.

Voice recognition and command interpretation are separate. Android's existing speech provider can require internet access. An entirely offline voice path would also need offline transcription. Start with text commands and test common family phrases before adding a speech model.

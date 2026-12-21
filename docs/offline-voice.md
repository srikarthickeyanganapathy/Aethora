# Voice control in Aethora 3.0.0

Install the matching 3.0.0 APK and Windows EXE. Aethora requires no voice folder or model installation. Streaming services can require sign-in or a subscription.

## Speaking

1. Open **Watch → Speak** and allow the phone microphone. Tamil (India) is the default for Tamil and Tanglish. Switch to English (India) for English requests. The phone remembers this choice.
2. Speak at your own pace. **Done** sends one command. Pauses can end an individual phone recognition session. Aethora starts another session and keeps your words together. Live partial text depends on the installed speech service.
3. Tap the transcript to edit it, or choose **Pause mic**, **Continue speaking**, **Clear** or **Cancel**. An unclear request stays on screen so you can add context.
4. **Hands-free** is optional. Choose 2, 4, 7 or 10 seconds after the last completed phrase. Close the panel to stop. Hands-free also stops after 90 seconds of inactivity, on disconnect, or when hidden.
5. **Speak replies on laptop** uses the default Windows speech voice when available. It is off by default. Visual feedback remains available. A search announcement confirms the request, not that playback has started.

## Voice typing

Select a text box on the TV first. On the phone open **Type → Voice typing**, speak and edit the transcript, then tap **Send text to TV**. Optionally select **Press Enter after sending**. These words are inserted as text without Tanglish conversion or command execution. Dictation targets a focused, editable website field. Passwords and some embedded frames are unsupported.

## Which app will respond?

The assistant checks the active Aethora browser page. Ask “what app is this?” or “இது என்ன ஆப்”. On TV Home include the app name in a play or search request. Inside a registered streaming service, “மலர் போடு” searches that service. Unrecognized speech does not start a YouTube search.

| What you say | Requested action |
| --- | --- |
| Volume 50 வை · sound 30 increase pannu · volume 20 kammi pannu | Set 50%, add 30 points or subtract 20 points |
| சத்தத்தை கொஞ்சம் குறை · sound a yethu | Subtract or add 10 points, bounded to 0–100 |
| Current volume · mute · unmute | Read Windows volume or change mute state |
| Netflix podu · Hotstar la Pandian Stores podu | Open Netflix or play the matching Hotstar show |
| YouTube la Ilaiyaraaja songs podu | Play in YouTube TV |
| இதை போடு · play that · play second video | Open the video under the pointer, the highlighted video or a numbered visible result |
| Pause · play · rewind 30 seconds · forward 2 minutes · start over | Control a visible player |
| Previous video · அடுத்தது போடு · முந்தைய எபிசோட் போடு | Navigate the current service |
| Full screen · exit fullscreen · subtitles on · speed 1.5 | Use exposed player features |
| Come outside · வெளிய வா · scroll down · page up · left · OK | Go back, scroll, navigate and select |
| Close all apps · go home | Return to TV Home and close secondary kiosk tabs. Personal Windows apps stay open |
| Screen off · wake screen · laptop sleep · restart laptop · shut down laptop | Approved Windows access required. Sleep, restart and shutdown require a separate phone tap |
| Open remote · open trackpad · open live screen · open desktop | Switch phone controls subject to existing permissions |
| Open Aethvyr settings · play with Aethvyr · open local videos | Open settings, scan for a video or show the laptop file picker |
| Aethvyr auto resume off · Aethvyr default speed 1.5 · Aethvyr cinema | Change supported popup controls |
| Reset Aethvyr settings · Aethvyr clear streams · Aethvyr download | Ask for confirmation on an approved phone |

**Coverage limits** — Voice uses the same TV and device permissions as the remote. File choice, pairing, credentials, permission grants, precise mouse movement and arbitrary keyboard shortcuts stay manual. For multiple Aethvyr streams, choose the intended one on the phone. A site with an inaccessible player, hidden controls or no identifiable media card may need the remote. Only use voice with trusted sites.

Android uses its installed speech service. Web recognition requires a supported browser, microphone permission and a secure context such as HTTPS. The provider can use the internet and may process audio remotely. Tamil and English recognition quality depends on that service. The laptop does no speech recognition.

**Privacy** — Nearby voices can trigger actions. Use manual Done if other people are talking nearby. Do not speak sensitive information. The console logs raw and normalized transcripts, the intent and the command when running from source. The windowed EXE has no console. Aethora does not store microphone recordings.

## Teach the phone an app name

If Android keeps mishearing a name, choose **Watch → Speak → Teach an app name**. Select the app, tap **Record phrase** and say exactly what you normally say. Check the captured words and tap **Save on this phone**. This practice request does not run a TV command. When the phone hears those same words again, the saved app opens when the request is sent.

One phrase per app is stored on this phone. You can replace it or choose **Forget saved phrase**. Only phrases you deliberately save are retained. A saved phrase takes priority over ordinary commands, so choose distinctive words. Clearing app data clears these shortcuts.

For a new customer website, use **TV Home → Settings → Add website**. Give it a short name. Optionally enter up to eight comma-separated **Voice names** in Tamil, Tanglish or English. These apply to all paired phones. The service also matches the website name and the brand in its domain. Launching a known app opens the same URL as tapping its tile. A newly saved website does not need a code change.

## Follow-up requests

* On TV Home, try “open this one”, “இரண்டாவது ஆப் திற” or “open the app on the right”. Positions count the actual tiles, including Local videos.
* Say “இப்ப என்ன ஓடுது?” or “what is playing?” to show the supported app and available playback details on the phone. A title appears only if the player exposes it. No screenshot or page text is sent for analysis.
* After a voice search, say “same thing on Netflix” or “அதையே ஹாட்ஸ்டார் ல தேடு”. After adjusting volume, say “இன்னும் கொஞ்சம்”. The last voice search and repeatable controls are available for up to 90 seconds on that connection.
* Say “stop listening” or “கேட்பதை நிறுத்து” to stop hands-free mode. Use **Close** if the phone has trouble recognizing the phrase.

## Changing episodes

While a show is playing, say **அடுத்தது போடு**, **முந்தைய எபிசோட் போடு**, “adutha episode podu” or “previous episode”. There is no need to repeat the app name. Aethora checks the active TV page for a player button or a numbered list with a current episode. For Hotstar it can also load the current series list temporarily. Numbered navigation stays within the same season. Missing controls, gaps and ambiguous matches leave the current page alone. YouTube TV uses its own result row. A manually opened YouTube video may have no previous result.

## Search and play on other websites

Say **“Hotstar la Pandian Stores podu”** or **“ஹாட்ஸ்டார் ல பாண்டியன் ஸ்டோர்ஸ் போடு”**. Aethora looks for the matching series and follows its Latest Episode link. Hotstar currently lists the active series as Pandian Stores 2. The episode number comes from the site. To browse without playing, say **“Hotstar la Pandian Stores thedu”** instead.

## Automatic Tanglish search

Use Tamil (India) for Tamil and mixed speech. After identifying the command and app, Aethora converts Tamil letters in the search title to Tanglish locally. For example, “மலர் season 2” becomes “malar season 2”. It works for new titles on YouTube TV, built-in services and customer websites. No setup or downloaded model is required. This changes spelling, not meaning. **Type** remains available for entering a particular spelling.

For website playback, Aethora checks both Tamil and Latin result labels. If there is no matching title, it tries the original Tamil once. It stops at sign-in prompts. YouTube TV and search-only requests use a single search. Search URLs encode spaces as `%20`. A site can still display a plus in its own address bar.

A saved `title_aliases` spelling can override conversion on a customer site. This is optional. For example, `"title_aliases": {"மலர்": "Flower"}` helps if a site uses a translated title. The current Hotstar spelling for “பாண்டியன் ஸ்டோர்ஸ்” is “Pandian Stores”.

## Customer website setup

For a customer website, go to **TV Home → Settings → Add website**. Save the final address after any redirection and give the site a short name. Leave **Search path** blank to try its visible search box. If the site has a stable results URL, enter only the relative path and replace the title with `{query}`, for example `/find?title={query}`. Then try “Lemon la Evening Sun podu” with the name and title you use.

The assistant looks for a matching title and prefers a Latest Episode control. Otherwise it checks the matching title page for visible dates, season and episode numbers, or a movie Play control. It cannot see unloaded pages of episodes, closed season menus or some embedded players. The highest visible episode may differ from the latest released episode. Sites with different title spellings, private player controls or another domain may require the remote. The phone shows success only when playback time advances in an accessible player.

If sign-in is required, complete it in the Aethora kiosk once, then repeat the request. The assistant does not complete purchases, subscriptions or sign-in prompts.

## Routing

The client sends a single authenticated `voice_text` command with a `text` field and an optional saved app ID verified against the current catalog. See [the rules](../core/voice_intents.py) and [the dispatch code](../core/ws_controller.py). No model files or download step are used. Voice actions use allowlisted controls. Windows access remains subject to laptop approval.

Custom entries in apps.json can include an **aliases** array and a relative **search_path** with a **{query}** placeholder. For example, add `"aliases": ["படங்கள்", "my films"], "search_path": "/find?title={query}"` to an existing website entry. Without a template Aethora looks for a visible search field. Website search routes, login and consent prompts vary. If a search fails, use **Type** on the remote.

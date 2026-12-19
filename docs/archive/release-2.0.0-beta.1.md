# MOM TV v2.0.0-beta.1 — Speak Tamil, search in Tanglish

This prerelease brings Tamil voice search and hands-free episode controls to the Windows TV host and Android remote. The stable release stays available.

## What changed

- Say **“Netflix la சிறகடிக்க ஆசை podu”** to search for **siragadikka aasai**. MOM TV converts the title after it recognizes the app and action. No show list or manual aliases are required.
- Mix languages naturally. **“மலர் season 2”** becomes **malar season 2**. Spoken searches work with YouTube TV, built-in streaming apps and websites you add.
- When a supported website cannot match a playback request in Tanglish, MOM TV tries the Tamil title once. It can recognize a Tamil result even when the search used Latin letters. YouTube TV uses its own results, and search-only requests leave you on the first results page.
- Say **“அடுத்தது போடு”** or **“முந்தைய எபிசோட் போடு”** to change episodes in the current app. MOM TV looks for player buttons and numbered episodes. If it cannot identify the next episode, it keeps the current app open.
- On JioHotstar, try **“ஹாட்ஸ்டார் ல பாண்டியன் ஸ்டோர்ஸ் போடு”** to open the matching latest episode. On other sites, use **thedu** instead of **podu** to browse results.
- Search URLs encode spaces as `%20`. Customer sites can use their own search field or a saved search path.
- Phone speech recognition and lightweight Windows text conversion require no downloaded MOM TV voice models. The Android speech provider may require internet access. Aethvyr stays at 2.10.6.

## Installing the beta

1. Keep your previous installers. Close MOM TV and run **MOM-TV-2.0.0-beta.1.exe** from a writable folder on Windows.
2. Install **MOM-TV-2.0.0-beta.1.apk** on Android. Open **Watch → Speak** or **Hands-free** and select Tamil (India).
3. Use **SHA256SUMS.txt** to verify the files. The Windows executable is unsigned and the APK uses the development signing key.

## Known limits

Tanglish spelling varies. Automatic conversion represents sounds and cannot guarantee the spelling a service uses. Try the site's exact title with **Type** when needed. Sign-in, subscriptions, embedded players and hidden episode controls can still require the remote. Playback tests on public pages do not verify paid account access.

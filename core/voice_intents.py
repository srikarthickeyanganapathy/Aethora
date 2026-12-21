"""Phone transcripts in, ordinary TV remote commands out. No audio or model runtime."""
from core.voice_actions import action
from difflib import SequenceMatcher
import re
import unicodedata
from urllib.parse import urlsplit

FILLERS = set("konjam கொஞ்சம் pannu பண்ணு pannunga pannungga பண்ணுங்க பண்ணுங்கள் please tv la ல".split())
VERBS = set("போடு போடுங்க போடுங்கள் podunga watch வை காட்டு தேடு தேடுங்க திற ஓபன் போட்டு podu podunga vai kaatu play open launch search find thedu ப்ளே பிளே".split())
ALIASES = {
    "youtube": "youtube|you tube|யூடியூப்|யூ டியூப்|யூட்யூப்|யூடியூபில்|யூடூப்|யூ டியுப்|யூடியுப்",
    "netflix": "netflix|net flix|நெட்பிளிக்ஸ்|நெட்ஃப்ளிக்ஸ்|நெட்ஃபிளிக்ஸ்|நெட் பிளிக்ஸ்|நெட் ஃப்ளிக்ஸ்|நெட் ப்ளிக்ஸ்|நெட்ப்ளிக்ஸ்|நெட்ஃபிலிக்ஸ்|net flex|netflex",
    "hotstar": "hotstar|hot star|jio hotstar|jiohotstar|ஹாட்ஸ்டார்|ஹாட் ஸ்டார்|ஜியோ ஹாட்ஸ்டார்|ஜியோ ஹாட் ஸ்டார்|ஜியோஹாட்ஸ்டார்|ஜியோ சினிமா|jio cinema|jiocinema",
    "primevideo": "amazon prime video|amazon prime|prime video|பிரைம் வீடியோ|அமேசான் பிரைம்|அமேசான் பிரைம் வீடியோ",
    "sonyliv": "sony liv|sony live|சோனி லிவ்|சோனி லைவ்",
    "sunnxt": "sun nxt|sun next|சன் நெக்ஸ்ட்",
    "local": "local videos|local video|local files|லோக்கல் வீடியோ|லோக்கல் வீடியோக்கள்",
    "jiosaavn": "jiosaavn|jio saavn|jio savan|ஜியோசாவ்ன்|ஜியோ சாவன்",
    "zee5": "zee5|zee five|zee 5|z five|z 5|ஜீ பைவ்|ஜீ ஃபைவ்|ஜீ 5|ஜி 5|ஜி பைவ்|ஜீ5|ஜி5|zee பைவ்",
    "airtelxstream": "airtel xstream|airtel|airtel x stream|airtel extreme|airtel stream|ஏர்டெல்|ஏர்டெல் எக்ஸ்ட்ரீம்|ஏர்டெல் எக்ஸ் ஸ்ட்ரீம்|ஏர்டெல் எக்ஸ்ட்ரிம்|ஏர்டெல் எக்ஸ்ட்ரீம் ப்ளே|airtel xstream play",
    "netmirror": "netmirror|net mirror|நெட் மிரர்|நெட்மிரர்|net மீரர்|நெட் மீரர்",
}


def normalize(text):
    words = re.sub(r"[^\w\u0b80-\u0bff]+|_", " ", unicodedata.normalize("NFC", text.lower()))
    return " ".join(w for w in words.split() if w not in FILLERS)


def control(text):
    def has(stems):
        return any(word.startswith(root) for word in text.split() for root in stems.split())

    if has("மியூட் ம்யூட் mute unmute silent"):
        return {"cmd": "volume", "action": "mute"}
    if has("சத்த சவுண்ட வால்யூம் வால்யூம sath sound vol audio"):
        for action, roots in (
            ("down", "குறை கொறை கம்மி கீழ kura kora kammi down low less reduc decreas"),
            ("up", "ஏத்து ஏற்ற கூட்டு ஜாஸ்தி அதிக மேல yeth ethu koot jaasthi jasthi up high more increas rais"),
            ("mute", "நிறுத்து off stop"),
        ):
            if has(roots):
                return {"cmd": "volume", "action": action}
    if text in {"home","home போ","home screen","home screen போ","home screen po","home po","go home","go to home","go to home screen","go to homepage","homepage","ஹோம்","ஹோம் போ","முகப்பு","முகப்பு போ","close all apps and come to homepage"}:
        return {"cmd": "home"}
    if has("rewind பின்னோக்கி") or text in {"go back ten seconds", "பத்து செகண்ட் பின்னாடி"}:
        return {"cmd": "key", "key": "rewind"}
    if has("forward முன்னாடி") or "skip ahead" in text:
        return {"cmd": "key", "key": "forward"}
    for key, roots in (("back", "பின்னாடி பேக் back"), ("pause", "நிறுத்த பாஸ் pause stop niruth"),
                       ("fullscreen", "fullscreen பெருசா"), ("subtitles", "caption subtitle")):
        if has(roots) or (key == "fullscreen" and "full screen" in text):
            return {"cmd": "key", "key": key}
    if has("resume ஓட்டு தொடரு") or text in {"play", "ப்ளே", "பிளே", "play again", "continue", "thirumba play", "மறுபடியும் பிளே"}:
        return {"cmd": "key", "key": "play"}


def match_app(words, apps):
    # Prefer exact and longer names. Fuzzy matching is limited to comparable name spans.
    best, match = (0, 0, 0), (None, words)
    for app in apps:
        key = app.get("id") or app.get("app")
        if not isinstance(key, str) or not key:
            continue
        names = [key, app.get("app"), re.split(r" [–—|] ", app.get("name") or "")[0]]
        # Site titles often contain a marketing tagline beyond the brand name.
        if app.get("url") and key.startswith("custom_"):
            domain = urlsplit(app["url"]).hostname or ""
            brand = domain.removeprefix("www.").split(".")[0]
            if len(brand) >= 4:
                names.append(brand)
        aliases = app.get("aliases", [])
        names += aliases if isinstance(aliases, list) else []
        names += ALIASES.get(key, "").split("|")
        for name in dict.fromkeys(n for n in names if isinstance(n, str)):
            alias = normalize(name) if isinstance(name, str) else ""
            if not alias:
                continue
            n = len(alias.split())
            for i in range(len(words) - n + 1):
                part = " ".join(words[i:i+n])
                if part.startswith(alias) and part[len(alias):] in {"ல", "லே", "இல்", "லை", "la", "லிருந்து", "ஐ"}:
                    part = alias
                score = 1 if part == alias else 0
                if not score and len(alias) >= 5 and abs(len(alias)-len(part)) <= 2:
                    score = SequenceMatcher(None, alias, part).ratio()
                # A close match of the entire brand beats a shorter exact prefix.
                rank = (n, score, len(alias))
                if score >= .84 and rank > best:
                    best = rank
                    match = key, words[:i] + words[i+n:]
    return match


LAUNCH_WORDS = (VERBS - {"search", "find", "தேடு", "thedu"}) | set(
    "the app application website site channel on in for me my to go take switch bring up start load "
    "watch show run turn now ku ah a ahh thora thiranga thiranthu vidu vanga podunga podu openpannu "
    "ஆப் ஆப்பை ஆப்ஸ் ஆப்பு ஆப்ப ஆப்ல தளத்தை க்கு ஐ பா இப்போ இப்ப டிவியில் டிவில "
    "திறந்து திறக்க திறக்கவும் திறங்க திறங்கள் விடு விடுங்க வையுங்க போடுங்கள் போடவும் போடுவியா "
    "காட்டுங்க தா கொடு கொடுங்க பண்ணவும் பண்ணிடு பண்ணிடுங்க பண்ணு பண்ணிக்கோ பண்ணுங்க பண்ணலாமா".split())


SAME_QUERY = {"same", "same thing", "same thing on", "same on", "that on", "it on",
              "search for the same thing on", "search for that on", "try that on", "try the same on",
              "அதே", "அதையே", "அதையே தேடு", "அதே தேடு", "athaye thedu", "same search", "same thing search"}
TILES = {
    "first": "first|1st|முதல்|முதலாவது|mudhal|firstu",
    "second": "second|2nd|இரண்டாவது|ரெண்டாவது|rendavathu|rendavadu",
    "third": "third|3rd|மூணாவது|மூன்றாவது|moonavathu",
    "last": "last|கடைசி|கடைசியா|kadaisi",
    "right": "right|next app|வலது|அடுத்த ஆப்|adutha app",
    "left": "left|previous app|இடது|முந்தைய ஆப்",
}


def reference(text):
    if text in {"what is playing", "what s playing", "what is open", "which app is open",
                "what am i watching", "what song is this", "இது என்ன பாட்டு", "என்ன ஓடுது",
                "இப்ப என்ன ஓடுது", "இது என்ன படம்", "எந்த ஆப்", "enna oduthu", "enna app"}:
        return {"cmd": "screen"}
    if text in {"again", "one more time", "more", "இன்னும் கொஞ்சம்", "இன்னும்", "innum", "once more"}:
        return {"cmd": "repeat"}
    if text in {"stop listening", "stop hands free", "கேட்பதை நிறுத்து", "மைக் ஆஃப்", "mic off"}:
        return {"cmd": "stop_listening"}
    if text in {"open this", "open this one", "open it", "open the selected app",
                "இதை திற", "இத திற", "இத ஓபன்", "இதை போடு", "idha open", "itha podu"}:
        return {"cmd": "tile", "slot": "selected"}
    if re.search(r"(?<!\S)(app|apps|one|ஆப்|ஆப்பை|இருக்குறதை|இருக்குறது|இருக்கிறதை)(?!\S)", text):
        for slot, names in TILES.items():
            if re.search(r"(?<!\S)(?:" + names + r")(?!\S)", text):
                return {"cmd": "tile", "slot": slot}


def episode_direction(words):
    # Match an entire transport request so titles like "The Next Karate Kid" survive.
    phrase = " ".join(words)
    match = re.fullmatch(
        r"(?:(?:play|watch|go to|show|the|பிளே|ப்ளே|ஒரு) )*"
        r"(?:(next|skip|அடுத்த(?:து|த|தை|துக்கு)?|அடுத்து|adutha[a-z]*|adutta[a-z]*|நெக்ஸ்ட்)"
        r"|(previous|prev|last|முந்தைய|முந்தின|முந்தியது|முந்தையது|போன|முன்னாடி|முன்|munthaya|mundhaya|mundhaiya|munnaadi|pona))"
        r"(?: (episode|ep|one|video|song|track|எபி(?:சோ|ஸோ)(?:ட்|டு|டை)|வீடியோ|பாட்டு|பாடல்|பாகம்))?"
        r"(?: (?:play|podu|podunga|vai|போடு|போடுங்க|போடுங்கள்|வை|காட்டு|பிளே|ப்ளே))*", phrase)
    if not match or (not match[3] and match[2] in {"last", "போன", "முன்னாடி", "முன்", "pona"}):
        return None
    return "next" if match[1] else "previous"


def route(raw, apps=()):
    text = normalize(raw)
    text = re.sub(r"^(?:hey aethora|aethora|hey jarvis|jarvis|ஜார்விஸ்|hey mom|மாம் டிவி) ", "", text)
    text = re.sub(r"^(?:(?:can you|could you|would you|will you|please|எனக்கு|டிவியில்|டிவில|டிவிலே) )+", "", text)
    if not raw.strip():
        raise ValueError("No speech heard")
    extra = action(text)
    if extra:
        if extra["cmd"] == "volume" and extra["action"] == "set":
            relative = control(text)
            if relative and relative.get("action") in {"down","up"}:
                extra["action"] = relative["action"]
        return extra
    catalog = list(apps)
    catalog += [{"id": key} for key in ALIASES if not any(a.get("id") == key for a in catalog)]
    app, words = match_app(text.split(), catalog)
    if app and " ".join(words) in SAME_QUERY:
        return {"cmd": "same_query", "destination": app}
    if not app:
        contextual = reference(text)
        if contextual:
            return contextual
    if app:
        # Discard app-opening boilerplate only when it accounts for the whole remainder.
        # Titles such as "The Office" must survive a request like "play The Office on Netflix".
        rest = " ".join(words)
        if rest and all(word in LAUNCH_WORDS for word in words):
            words = []
        elif rest:
            rest = re.sub(r"^(?:app|ஆப்|ஆப்பில்|ஆப்ல|இல்|ல) ", "", rest)
            rest = re.sub(r" (?:on|in|from|using|on the|on the app|for me)$", "", rest)
            words = rest.split()
    if app and " ".join(words) in {"play this","play that","இதை போடு","அதை போடு","play highlighted video"}:
        return dict(cmd="tile",slot="selected",destination=app)
    if direction := episode_direction(words):
        packet = {"cmd": "episode", "direction": direction}
        if app:
            packet["destination"] = app
        return packet
    if not app and (command := control(text)):
        return command
    play = any(w in {"போடு", "போடுங்க", "போடுங்கள்", "podu", "podunga", "play", "watch", "ப்ளே", "பிளே"} for w in words)
    latest = False
    if app and app not in {"youtube", "local"}:
        title = " ".join(words)
        title = re.sub(r"^(?:play|watch|show me) (?:the )?(?=latest|newest|most recent)", "", title)
        cleaned = re.sub(r"(?<!\S)(?:(?:most recent|latest|newest|லேட்டஸ்ட்|லேட்டஸ்டு|இன்றைய|இன்னைக்கு|புதிய|புது|innaiku|inniku) "
                         r"(?:episode|எபிசோட்|எபிஸோட்|எபிசோடு|எபிசோடை))(?: of)?(?!\S)", "", title)
        latest = title != cleaned
        words = cleaned.split()
    while words and words[-1] in VERBS:
        words.pop()
    while words and words[0] in VERBS:
        verb = words.pop(0)
        if verb == "search" and words[:1] == ["for"]:
            words.pop(0)
    if app == "local" and not words:
        return {"cmd": "aethvyr_local"}
    if app == "local":
        app = None
    if app and not words:
        return {"cmd": "launch", "app": app}
    query = " ".join(words) or text or raw.strip()
    if not app:
        if words and (play or set(text.split()) & {"search", "find", "thedu", "தேடு", "தேடுங்க", "காட்டு"}):
            return dict(cmd="context_query", query=query, play=play)
        return dict(cmd="clarify", answer="What should I do? Say an app name or add a command.")
    if play and app == "youtube":
        return {"cmd": "youtube_play", "query": query}
    if app and app != "youtube" and (play or latest):
        return {"cmd": "site_play", "destination": app, "query": query, "latest": latest}
    return {"cmd": "search", "destination": app or "youtube", "query": query}

"""Phone transcripts in, ordinary TV remote commands out. No audio or model runtime."""
from difflib import SequenceMatcher
import re
import unicodedata

FILLERS = set("konjam கொஞ்சம் pannu பண்ணு pannunga pannungga பண்ணுங்க please tv la ல".split())
VERBS = set("போடு போடுங்க வை காட்டு தேடு தேடுங்க திற ஓபன் போட்டு podu podunga vai kaatu play open launch search find thedu ப்ளே பிளே".split())
ALIASES = {
    "youtube": "youtube|you tube|யூடியூப்|யூ டியூப்|யூட்யூப்|யூடியூபில்",
    "netflix": "netflix|net flix|நெட்பிளிக்ஸ்|நெட்ஃப்ளிக்ஸ்|நெட்ஃபிளிக்ஸ்|நெட் பிளிக்ஸ்",
    "hotstar": "hotstar|hot star|jio hotstar|jiohotstar|ஹாட்ஸ்டார்|ஹாட் ஸ்டார்|ஜியோ ஹாட்ஸ்டார்",
    "jiosaavn": "jiosaavn|jio saavn|jio savan|ஜியோசாவ்ன்|ஜியோ சாவன்",
    "zee5": "zee5|zee five|zee 5|ஜீ பைவ்",
    "airtelxstream": "airtel xstream|airtel|ஏர்டெல்",
    "netmirror": "netmirror|net mirror|நெட் மிரர்",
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
    if has("ஹோம் home முகப்பு"):
        return {"cmd": "home"}
    if has("அடுத்த adutha adutta next skip"):
        return {"cmd": "youtube_next"}
    for key, roots in (("back", "பின்னாடி பேக் back"), ("pause", "நிறுத்த பாஸ் pause stop niruth"),
                       ("fullscreen", "fullscreen பெருசா"), ("subtitles", "caption subtitle")):
        if has(roots) or (key == "fullscreen" and "full screen" in text):
            return {"cmd": "key", "key": key}
    if has("resume ஓட்டு தொடரு") or text in {"play", "ப்ளே", "பிளே", "play again"}:
        return {"cmd": "key", "key": "play"}


def match_app(words, apps):
    # Prefer exact and longer names. Fuzzy matching is limited to comparable name spans.
    best, match = (0, 0), (None, words)
    for app in apps:
        key = app.get("id") or app.get("app")
        if not isinstance(key, str) or not key:
            continue
        names = [key, app.get("app"), re.split(r" [–—|] ", app.get("name") or "")[0]]
        aliases = app.get("aliases", [])
        names += aliases if isinstance(aliases, list) else []
        names += ALIASES.get(key, "").split("|")
        for name in names:
            alias = normalize(name) if isinstance(name, str) else ""
            if not alias:
                continue
            n = len(alias.split())
            for i in range(len(words) - n + 1):
                part = " ".join(words[i:i+n])
                if part.endswith(("ல", "la")) and part.removesuffix("ல").removesuffix("la") == alias:
                    part = alias
                score = 1 if part == alias else 0
                if not score and len(alias) >= 5 and abs(len(alias)-len(part)) <= 2:
                    score = SequenceMatcher(None, alias, part).ratio()
                if score >= .84 and (score, len(alias)) > best:
                    best = score, len(alias)
                    match = key, words[:i] + words[i+n:]
    return match


def route(raw, apps=()):
    text = normalize(raw)
    if not raw.strip():
        raise ValueError("No speech heard")
    catalog = list(apps)
    catalog += [{"id": key} for key in ALIASES if not any(a.get("id") == key for a in catalog)]
    app, words = match_app(text.split(), catalog)
    if not app and (command := control(text)):
        return command
    play = any(w in {"போடு", "போடுங்க", "podu", "podunga", "play", "ப்ளே", "பிளே"} for w in words)
    while words and words[-1] in VERBS:
        words.pop()
    while words and words[0] in VERBS:
        verb = words.pop(0)
        if verb == "search" and words[:1] == ["for"]:
            words.pop(0)
    if app and not words:
        return {"cmd": "launch", "app": app}
    query = " ".join(words) or text or raw.strip()
    if play and app in {None, "youtube"}:
        return {"cmd": "youtube_play", "query": query}
    return {"cmd": "search", "destination": app or "youtube", "query": query}

"""One bounded media action per utterance. The language model never generates commands."""
import re
import unicodedata

EXAMPLES = {
    "desktop": "show my desktop|minimize all the windows|take me to the desktop|டெஸ்க்டாப் காட்டு|desktop காட்டு",
    "files": "open file explorer|show me my files|open my files|ஃபைல்ஸ் காட்டு|files open பண்ணு",
    "switch": "switch to the last app|change windows|switch apps|go to the previous window|அடுத்த ஆப் காட்டு|app மாத்து",
    "scroll_down": "scroll down|go down the page|move the page down|கீழே போ|கீழே ஸ்க்ரோல் பண்ணு",
    "scroll_up": "scroll up|go up the page|move the page up|மேலே போ|மேலே ஸ்க்ரோல் பண்ணு",
    "louder": "turn up the volume|make it louder|I can barely hear anything|I cannot hear what they are saying|speak louder|increase the sound|it's too quiet|சத்தம் கூட்டுங்க|கொஞ்சம் சத்தமா வை|கொஞ்சம் சத்தத்தை அதிகரிக்கவும்|கேட்கவில்லை|குரல் தெளிவாக கேட்கல|வால்யூம் அதிகப்படுத்து|சத்தம் பத்தல|volume konjam kootu",
    "quieter": "turn down the volume|make it quieter|it is too loud|lower the sound|சத்தம் கொஞ்சம் குறை|ரொம்ப சத்தமா இருக்கு|வால்யூம் கம்மி பண்ணு|sound konjam kammi pannu",
    "mute": "mute the sound|silence the TV|turn the sound off|சத்தத்தை நிறுத்து|மியூட் பண்ணு",
    "pause": "pause the video|do you mind pausing for a second|stop the movie for a moment|hold on a minute|pause playback|கொஞ்சம் நிறுத்து|பாட்டை நிறுத்து|பாட்டை கொஞ்சம் நிறுத்துங்க|pause பண்ணு|pause பண்ணுங்க|பாஸ் பண்ணு|வீடியோவை நிறுத்து|pause pannunga",
    "play": "resume playback|continue the movie|start playing again|keep watching|மறுபடியும் போடு|வீடியோவை தொடரு|திரும்ப ஓட விடு|play பண்ணு|play பண்ணுங்க",
    "back": "go back|back போ|return to the previous page|take me to the last screen|பின்னாடி போ|முந்தைய பக்கத்துக்கு போ|back po",
    "home": "show the TV home page|go back to the start menu|முகப்பு பக்கத்திற்கு போ|ஹோம் ஸ்கிரீன் போ",
    "fullscreen": "make the picture bigger|could you make the screen bigger|fill the whole screen|full screen|expand the video|பெரிய திரையில் காட்டு|முழு திரையில் போடு|full screen la podu|full screen பண்ணு|பெருசா காட்டு",
    "captions": "show subtitles|turn on closed captions|put the words on the screen|வசனம் போடு|சப்டைட்டில் போடு",
    "rewind": "go back ten seconds|rewind the movie|play that bit again|கொஞ்சம் பின்னாடி ஓட்டு",
    "forward": "skip forward ten seconds|fast forward|skip ahead a little|கொஞ்சம் முன்னாடி ஓட்டு",
    "live": "show me the laptop screen|open live screen|see the computer display on my phone|லேப்டாப் திரையைக் காட்டு|கம்ப்யூட்டர் ஸ்கிரீன் காட்டு",
    "remote": "show the remote control|open the remote|ரிமோட் காட்டு",
}
APPS = {
    "youtube": r"you\s*tube(?: tv)?(?:ல|la)?|யூ\s*டியூப்(?:ல)?|யூட்யூப்|யூ ட்யூப்|யூ டியூப்ல|யூடியூபில்|யூடியூப்லே",
    "netflix": r"net\s*flix|நெட்\s*(?:ஃப்|ப்)(?:லிக்ஸ்|ளிக்ஸ்|பிளிக்ஸ்)|நெட்பிளிக்ஸ்|நெட்ஃபிளிக்ஸ்|நெட் பிளிக்ஸ்|நெட் ஃப்ளிக்ஸ்|நெட்ப்ளிக்ஸ்|நெட்ஃப்ளிக்ஸ்",
    "hotstar": r"(?:jio\s*)?hot\s*star|(?:ஜியோ\s*)?ஹாட்\s*ஸ்டார்",
    "zee5": r"zee\s*(?:5|five)|ஜீ\s*(?:5|ஃபைவ்)",
    "airtelxstream": r"airtel(?:\s*(?:x|ex)?\s*stream)?|ஏர்டெல்",
    "netmirror": r"net\s*mirror|நெட்\s*மிரர்",
}
BLOCK = re.compile(r"\b(?:delete|buy|pay|password|purchase|install|uninstall|order|shutdown|shut down|turn off the laptop|restart|sign out|log out|erase|remove|send|format|transfer|pair|download|run|never|not|don t|cancel|stop listening|and then|then)\b|வேண்டாம்|வேணாம்|அழி|வாங்கு|செய்யாதே|பண்ணாத|போடாத|பணம்|வேணா|வேண்டா|க்காத|டாதே|த்தாத|ல்லாத|பண்ண வேணா|கூட்டாத|குறைக்காத|நிறுத்தாத|திறக்காத|ஆக்காத|விடாத|காட்டாத|மாத்தாத|முடிக்காத|நிறுத்த வேண்டாம்|ரத்து")
DIRECTIONS = {
    "quieter": r"down|lower|decrease|reduce|quieter|softer|less|too loud|kammi|kura[iey]|korai|kora|kurainga|குறை|குறைங்க|கம்மி|குறைக்க|கொரை|அதிகமா இருக்கு|அதிகமாக இருக்கு|குறைச்சு|குறைத்து|குறைக்கணும்|குறைத்துவிடு|குறைக்கவும்|குறைக்க முடியுமா|குறைக்கலாமா|குறையுங்கள்|கொறை|கொறச்சு|குறைங்கப்பா|korachu|kuraichu|korainga|romba loud|ரொம்ப சத்த",
    "louder": r"up|louder|raise|increase|higher|more|too quiet|barely hear|can t hear|koot|koott|eth(u|i)|கூட்டு|கூட்டுங்க|உயர்த்து|கூட்டி|ஏத்து|அதிகப்படுத்து|சத்தமா வை|பத்தல|கூட்டணும்|கூட்டிக்கோ|கூட்டவும்|கூட்ட முடியுமா|அதிகமாக்கு|அதிகரிக்க|அதிகரிச்சு|ஏத்தி|ஏத்துங்க|kootu|koottu|kootunga|ethunga|jaasthi",
}


def normalize(text):
    text = unicodedata.normalize("NFC", text).lower()
    text = re.sub(r"[^\w\u0b80-\u0bff]+", " ", text).strip()
    return re.sub(r"^(.+) \1$", r"\1", text)


def _match(pattern, text):
    return re.search(r"(?:^| )(?:" + pattern + r")(?= |$)", text)


def interpret(raw, semantic):
    text = normalize(raw)
    if not text or BLOCK.search(text) or "://" in raw or len(text.split()) > 24:
        return {}
    text = re.sub(r"்{2,}", "்", text)
    # Spoken Tamil frequently joins verbs, and sandhi can add a consonant before the next word.
    text = re.sub(r"(படத்தை|சத்தத்தை|வீடியோவை|பாட்டை|வால்யூமை|திரையை|ஸ்கிரீனை)[கசதப]்(?= )", r"\1", text)
    text = re.sub(r"(நிறுத்தி|ஓட|போட்டு)(?:[கசதப]்)? *(வை|விடு|கொடு|குடு)(?= |$)", r"\1 \2", text)
    text = re.sub(r" (?:நிறுத்திவிடு|நிறுத்திடு|நிறுத்திடுங்க)$", " நிறுத்து", text)
    text = re.sub(r"^(?:please|ப்ளீஸ்|பிளீஸ்|தயவு செய்து|தயவுசெய்து) ", "", text)
    text = re.sub(r" (?:போட்டுக் கொடு|போட்டு குடு|போட்டு கொடு|போடுங்க|போடுங்களேன்|podunga|pottu kudu)$", " போடு", text)
    text = re.sub(r" (?:பண்ணுங்க|பண்ணுங்களேன்|பண்ணுமா|pannunga|pannu)$", " பண்ணு", text)
    apps = [(key, _match(pattern, text)) for key, pattern in APPS.items()]
    apps = [(key, m) for key, m in apps if m]
    if _match(r"no|dont|don t|வேண்டாம்|வேணாம்|venam|vendam|pannatha|pannadha|podatha|podadha|vena|venda|pannathe|kootatha|kuraikatha|cancel", text):
        return {}
    if len(apps) > 1 or re.search(r"\b(?:and|or) (?:pause|play|open|mute|go|turn|skip)\b", text):
        return {}
    # Common short-command substitutions in the offline Tamil decoder.
    # Accept joined words or a damaged final vowel only with a complete Next stem.
    if (re.fullmatch(r"(?:[அபத]டுத்தது|அடுத்த பாட்டு) *(?:போ+டு|[கவ]ோடு|ஓடு|ோடு|போ்ட)", text)
            or text in {"வேற பாட்டு போடு", "வேறு பாட்டு போடு"}):
        return {"action": "next"}
    if re.fullmatch(r"(?:(?:please|play|go to|the|show|skip to|ஒரு|இப்போ|இப்ப) )*(?:next|அடுத்தது|அடுத்தத|அடுத்ததை|அடுத்த|அடுத்தப்|அடுத்ததா|நெக்ஸ்ட்|adutha(?:thu|dhu)?)(?: (?:one|video|song|track|பாட்டு|பாட்டை|பாடலை|பாடல்|வீடியோ|வீடியோவை|paatu|pattu|songah))?(?: (?:போடு|போடுங்க|போடுங்கம்மா|போடுங்களேன்|பண்ணு|பிளே பண்ணு|play பண்ணு|podu|please))?", text):
        return {"action":"next"}
    if _match(r"(?:open |play )?(?:local video|local videos|local files|லோக்கல் வீடியோ|லோக்கல் வீடியோக்கள்)", text):
        return {"action":"local"}
    if not apps:
        direct = {
            "play": r"(?:பிளே|ப்ளே|play) பண்ணு|(?:மறுபடியும்|திரும்ப|மீண்டும்) (?:போடு|ஓட விடு|பிளே பண்ணு)|thirumba podu|marubadiyum podu",
            "pause": r"(?:(?:பாட்டு|பாட்டை|படத்தை|படத்த|வீடியோவை[க்]*|வீடியோ|அதை|இதை) )?(?:(?:கொஞ்சம்|ஒரு நிமிஷம்|ஒரு நிமிடம்|ஒரு செகண்ட்|konjam) )?(?:நிறுத்து|நிறுத்துங்க|நிறுத்தி வை|நிறுத்தி வையுங்க|நிப்பாட்டு|நிறுத்தி வைக்க முடியுமா|niruthu|niruthunga|(?:பாஸ்|pause) பண்ணு)",
            "fullscreen": r"make (?:the |this )?(?:movie|video|picture) full ?screen|(?:(?:படத்தை|வீடியோவை|ஸ்கிரீனை|screen|திரையை) )?(?:கொஞ்சம் )?(?:(?:பெருசா|பெருசாக|பெரிதாக|பெரிசா|perusa|perusaah) (?:காட்டு|பண்ணு|kaatu)|(?:ஃ?புல் ?ஸ்கிரீன்|full ?screen)(?:ல| ல| la)?(?: பண்ணு| போடு| podu| காட்டு)?)",
            "mute": r"(?:மியூட்|mute) பண்ணு|சத்தத்தை நிறுத்து|சத்தம் இல்லாம வை",
            "back": r"(?:பேக்|back|பின்னாடி|pinnadi) (?:போ|போங்க|po|ponga)",
            "rewind": r"(?:கொஞ்சம் |konjam )?(?:பின்னாடி|பின்நோக்கி|pinnadi) (?:ஓட்டு|நகர்த்து|போடு|ottu)",
            "forward": r"(?:கொஞ்சம் |konjam )?(?:முன்னாடி|முன்னோக்கி|munnadi) (?:ஓட்டு|நகர்த்து|போடு|ottu)",
            "captions": r"(?:சப்டைட்டில்|சப் டைட்டில்|subtitles?|வசனம்) (?:போடு|podu|காட்டு|on பண்ணு)",
            "live": r"(?:லேப்டாப்|கம்ப்யூட்டர்|laptop|computer) (?:திரையை|ஸ்கிரீன்|screen|ஸ்கிரீனை) (?:காட்டு|kaatu)",
        }
        for action, pattern in direct.items():
            if re.fullmatch(pattern, text):
                return {"action": action}
    if not apps and text in ("ஒரு பாட்டு போடு", "பாட்டு போடு", "தமிழ் பாட்டு போடு", "தமிழ் பாடல்கள் போடு"):
        return {"action":"search", "query":text.removesuffix(" போடு"), "destination":"youtube", "confirm":True}
    # Search parameters are copied from the utterance, never generated by the model.
    if not apps or apps[0][0] in {"youtube", "hotstar"}:
        query = text
        if apps:
            _, m = apps[0]
            query = " ".join((text[:m.start()] + " " + text[m.end():]).split())
            query = re.sub(r"^(?:ல|லே|la) ", "", query)
            if query in ("play பண்ணு", "ஓபன்", "ஓபன் பண்ணு", "திற", "play", "போடு", "podu", "play pannu", "open", "open பண்ணு"):
                return {"action": "open", "app": apps[0][0]}
        query = re.sub(r"^(?:(?:please|can you|could you|would you|on|in|la|ல|இல்|லே) )+", "", query)
        words = re.sub(r"^(?:search for|look for|find|search|play|show me|put on) ", "", query)
        words = re.sub(r" (?:on|in|from|please|போடு|போடுங்க|தேடு|காட்டு|podu|pottu kudu|play pannu|play பண்ணு)$", "", words)
        words = re.sub(r"^some ", "", words)
        if apps and apps[0][0] == "youtube" and words and not _match(
                r"open|launch|start|switch|go|watch|close|mute|pause|back|volume|ஓபன்|திற|நிறுத்து|மூடு|காட்டு|play|பண்ணு", words):
            return {"action":"search", "destination":"youtube", "query":words[:120], "confirm":True}
        if words != query and words and not _match(r"(?:the |this )?(?:video|movie|song|laptop|screen|last|previous|live|remote|again|that|it|back|my|a|full|computer)", words) and (
                re.match(r"^(search|look for|find|play |put on)", query) or (apps and not _match(r"open|switch|go|can you|ஓபன்", words)) or query.endswith("தேடு") or (query.endswith(("போடு", "podu")) and _match(r"பாட்டு|பாடல்|பாடல்கள்|பாட்டை|பாடலை|songs?|paatu|pattu|paadal|movie|படம்", words))):
            return {"action": "search", "query": words[:120], "destination": apps[0][0] if apps else "youtube",
                    "confirm": True}
    if apps:
        key, found = apps[0]
        extra = (text[:found.start()] + " " + text[found.end():]).strip()
        if _match(r"நிறுத்து|மூடு|பாஸ்|மியூட்|சத்தம்|pause|close|stop|quit|exit|mute|volume|back", extra):
            return {}
        direct = not extra or bool(_match(r"open|start|switch|launch|watch|go|show|play|podu|pannu|போடு|போடுங்க|திற|ஓபன்|காட்டு",extra))
        return {"action": "open", "app": key, "confirm": not direct}
    if _match(r"desktop|டெஸ்க்டாப்", text):
        return {"action":"desktop", "confirm":True}
    if _match(r"file explorer|files|ஃபைல்ஸ்|பைல்ஸ்", text):
        return {"action":"files", "confirm":True}
    if _match(r"switch (?:the )?(?:apps?|windows?)|previous window|app மாத்து|ஆப் மாத்து", text):
        return {"action":"switch", "confirm":True}
    if _match(r"scroll|page|ஸ்க்ரோல்|ஸ்க்ரால்", text):
        up = _match(r"up|மேல|மேலே|mela", text)
        down = _match(r"down|கீழ|கீழே|keela", text)
        if bool(up) != bool(down):
            return {"action":"scroll_up" if up else "scroll_down"}
    if _match(r"open|launch|start|search|find|install", text) and not _match(r"live|remote|playing|screen|menu", text):
        return {}
    if _match(r"rewind|ரிவைண்ட்", text):
        return {"action":"rewind"}
    if _match(r"forward|ஃபார்வர்ட்", text):
        return {"action":"forward"}
    if _match(r"(?:கேட்க|கேக்க|கேட்கவே) (?:முடியல|இல்லை)|கேட்கலை|கேக்கல|கேட்கவில்லை|கேட்கல|கேக்கலை|கேக்கவே இல்ல|கேட்கவே இல்ல|கேட்கலையே|கேக்கலையே|kekala|kekkala|kekave illa", text):
        return {"action":"louder"}
    if _match(r"volume|sound|audio|voice|hear|loud|quiet|சத்தம்|சத்தத்தை|சத்தத்த|சத்தமா|வால்யூம்|வால்யும்|வால்யம்|வால்யூமை|சவுண்ட்|சவுண்டு|சவுண்டை|சத்தம|saththama|sattam|satham|saththam|turn it|turn this|turn that", text):
        found = [k for k,p in DIRECTIONS.items() if _match(p,text)]
        if len(found) == 1:
            return {"action": found[0]}
        if len(found) > 1 or text in ("volume", "audio", "sound"):
            return {}
    clean = re.sub(r"^(?:please |can you |could you |would you )+| please$", "", text)
    aliases = {"pause":"pause","play":"play","resume":"play","back":"back","go home":"home","home":"home",
               "remote":"remote","mute":"mute","unmute":"mute","live screen":"live","rewind":"rewind",
               "fast forward":"forward","fullscreen":"fullscreen","subtitles":"captions","full screen":"fullscreen",
               "நிறுத்து":"pause","தொடரு":"play","பின்னாடி போ":"back","ரிமோட்":"remote"}
    if _match(r"(?:pause|stop)(?: the| this)? (?:music|video|movie|song|show)|pause பண்ணு|நிறுத்துங்க", clean):
        return {"action": "pause"}
    if _match(r"(?:play|resume|continue)(?: the| this)? (?:video|movie|show)|continue watching|play பண்ணு", clean):
        return {"action": "play"}
    if clean in ("take me back", "return to the last page", "go back please", "back போங்க"):
        return {"action": "back"}
    if clean in aliases:
        return {"action": aliases[clean]}
    for key, examples in EXAMPLES.items():
        if clean in examples.lower().split("|"):
            return {"action": key}
    if len(text) < 5:
        return {}
    action, score, gap = semantic(text)
    # Closely related opposites often embed together. Require an explicit direction.
    if action in {"louder", "quieter"} and not _match(DIRECTIONS[action], text):
        return {}
    if action not in EXAMPLES or score < .68 or gap < .075:
        return {}
    return {"action": action, "confirm": True}


def approximate_tamil(text):
    """Recover a single transcription slip in a familiar phrase. Never auto-execute."""
    from difflib import SequenceMatcher

    words = normalize(text)
    if BLOCK.search(words) or not re.fullmatch(r"[஀-௿ ]{9,60}", words):
        return {}
    # Only short, reversible media controls. Keep opposite directions distinct.
    phrases = {
        "pause": ("பாட்டை நிறுத்து", "வீடியோவை நிறுத்தி வை", "ஒரு நிமிஷம் நிறுத்து", "படத்தை நிறுத்து"),
        "play": ("மறுபடியும் போடுங்க", "திரும்ப ஓட விடு", "மறுபடியும் போடு", "மீண்டும் போடு"),
        "fullscreen": ("பெருசா காட்டு", "பெரிசா காட்டு", "படத்தை பெருசா காட்டு"),
        "louder": ("சத்தம் கூட்டுங்க", "சத்தத்தை கூட்டு", "சத்தம் ஏத்துங்க", "சத்தம் கூட்டு"),
        "quieter": ("சத்தம் குறைங்க", "சத்தத்தை குறைங்க", "சத்தம் குறை", "சத்தத்தை குறை"),
    }

    def letters(phrase):
        return phrase.replace("கொஞ்சம்", "").replace(" ", "").replace("த்தைக்", "த்தை")

    heard = letters(words)
    if len(heard) < 9:
        return {}
    matches = []
    for action, examples in phrases.items():
        score = max(SequenceMatcher(None, heard, letters(example)).ratio() for example in examples)
        matches.append((score, action))
    (score, action), (runner_up, _) = sorted(matches, reverse=True)[:2]
    if score < .88 or score - runner_up < .12:
        return {}
    if action in ("louder", "quieter"):
        stem = "குற" if action == "quieter" else ("கூட்", "ஏத்")
        if not words.split()[-1].startswith(stem):
            return {}
    return {"action": action, "confirm": True}


def assistant_request(text, semantic, *, uncertain=False, wake=False, known=None):
    """Route a deliberate spoken request to a known control or a YouTube title."""
    words = normalize(text)
    if (not words or BLOCK.search(words) or "://" in text or "@" in text or len(words.split()) > 24
            or _match(r"no|dont|don t|venam|vendam|pannatha|pannadha|podatha|podadha|vena|venda|pannathe|kootatha|kuraikatha|pin|otp|passcode", words)
            or re.search(r"(?:[0-9] *){6}", words)):
        return {}
    if words in {"வணக்கம்", "வணக்கம் டிவி", "hey", "hello", "hi", "search", "play something", "open", "find"}:
        return {}
    action = interpret(text, semantic) if known is None else known
    if not action and not wake:
        action = approximate_tamil(text)
    if not action:
        # A bare title is deliberate in Speak. Hands-free needs an explicit request.
        if (any(_match(pattern, words) for pattern in APPS.values()) or
                _match(r"volume|sound|சத்தம்|சத்தத்தை|சத்தத்தைக்|சவுண்ட்|கேட்க|desktop|windows|files|screen|scroll|pause|stop|mute|close|exit|power|cancel|வேண்டும்|வேணும்", words)):
            return {}
        title = re.sub(r"^(?:please |can you |could you |தயவு செய்து )*", "", words)
        title = re.sub(r"^(?:play|open|show me|find|search for|search|போடு|தேடு|ஓபன்) ", "", title)
        title = re.sub(r" (?:போடு|போடுங்க|போட்டு கொடு|தேடு|தேடுங்க|காட்டு|podu|podunga|play pannu|play பண்ணு|பிளே பண்ணு|open பண்ணு)$", "", title)
        if len(title) < 2 or not any(c.isalpha() for c in title) or (wake and title == words):
            return {}
        action = {"action":"search", "destination":"youtube", "query":title[:120]}
    if action.get("action") == "search" and action["destination"] == "youtube":
        # Only a deliberate search asks to browse. Titles and "போடு" ask to watch.
        action["query"] = re.sub(r"பாட்டு[பக]்$", "பாட்டு", action["query"])
        browse = _match(r"search|find|look for|show me|தேடு|தேடுங்க|காட்டு|thed[u]|சர்ச்", words)
        action["confirm"] = uncertain
        if not browse:
            action["action"] = "youtube_play"
    if uncertain and action:
        action["confirm"] = True
    return action

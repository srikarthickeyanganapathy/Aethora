"""Only explicit, bounded voice actions. Never accept shell commands or raw keys."""
import re

POWER = {
    "shutdown": "shutdown|shut down|switch off laptop|turn off laptop|power off laptop|ஷட் டவுன்|ஷட்டவுன்|லேப்டாப் ஆஃப்",
    "restart": "restart|reboot|ரீஸ்டார்ட்",
    "sleep": "sleep|ஸ்லீப்",
    "screen_off": "screen off|turn off screen|turn off display|ஸ்கிரீன் ஆஃப்",
    "wake": "screen on|wake screen|wake up|ஸ்கிரீன் ஆன்",
}
KEYS = {
    "up":"up|மேல|மேலே|mela", "down":"down|கீழ|கீழே|keela",
    "left":"left|இடது|இடதுபக்கம்", "right":"right|வலது|வலதுபக்கம்",
    "ok":"ok|okay|select|enter|ஓகே", "back":"come outside|come out|exit video|close video|வெளிய வா|வெளியே வா|veliya va",
    "pageup":"page up", "pagedown":"page down", "reload":"reload|refresh",
    "speed_up":"faster|speed up", "speed_down":"slower|slow down",
    "zoomin":"zoom in", "zoomout":"zoom out",
}
PLAYER = {
    "start":"from the beginning|play from beginning|restart video|start over|முதலில் இருந்து போடு",
    "exit_full":"exit fullscreen|exit full screen|small screen",
    "full":"fullscreen|full screen|முழு திரை",
    "captions_on":"subtitles on|captions on|enable subtitles",
    "captions_off":"subtitles off|captions off|disable subtitles",
    "scroll_up":"scroll up|மேல ஸ்க்ரோல்", "scroll_down":"scroll down|கீழ ஸ்க்ரோல்",
}
SETTINGS = {
    "auto resume":"autoResume", "auto fullscreen":"autoFullscreen", "simple mode":"simpleMode",
    "high contrast":"highContrast", "reduced motion":"reducedMotion", "show stats":"showStats",
    "ambient mode":"ambientMode", "smart skip":"smartSkip", "quick launch badge":"quickLaunchBadge",
    "default speed":"defaultSpeed", "quality cap":"qualityCap", "shader":"shader",
    "seek step":"seekStep", "skip seconds":"skipSeconds", "interface scale":"uiScale",
    "buffer":"maxBufferSec", "cache":"cacheSizeMB", "workers":"maxWorkers", "dvr":"dvrMinutes",
    "resource profile":"resourceProfile", "range acceleration":"rangeAccel", "auto hide":"autoHideMs",
}
NUMBERS = dict(zip("ten twenty thirty forty fifty sixty seventy eighty ninety hundred".split(), range(10,101,10)))
NUMBERS.update(zip("பத்து இருபது முப்பது நாற்பது ஐம்பது அறுபது எழுபது எண்பது தொண்ணூறு நூறு".split(),range(10,101,10)))


def popup(text):
    text = re.sub(r"^(?:open |play |launch |set )?(?:aethvyr|aethyr|aether|ஏத்விர்|ஏத்வயர்) *", "", text)
    if text in {"settings","change settings","options"}:
        return dict(cmd="phone",page="settings")
    if text in {"", "player", "controls", "open"}:
        return dict(cmd="phone", page="player")
    if text in {"play", "play this", "play current video", "launch", "play video"}:
        return dict(cmd="stream")
    if text in {"local", "local video", "local videos"}:
        return dict(cmd="aethvyr_local")
    base = dict(cmd="aethvyr_popup")
    if text in {"reset","reset settings","restore defaults","clear","clear streams","download"}:
        return dict(cmd="popup_confirm",action="clear" if text.startswith("clear") else "download" if text=="download" else "reset")
    if text in {"scan","toggle","mute","cinema","close","library"}:
        return dict(base, action=text)
    if text in {"original","light","enhance","dim","dark","black"}:
        return dict(base, action="mode" if text in {"original","light","enhance"} else "shade", value=text)
    for name, key in SETTINGS.items():
        if text.startswith(name+" "):
            value = text[len(name)+1:].removeprefix("to ")
            if key in {"defaultSpeed","uiScale"}:
                value = re.sub(r"^(\d+) (\d+)x?$",r"\1.\2",value)
            value = {"on":"true","off":"false","enable":"true","disable":"false"}.get(value,value)
            return dict(base,action="set",key=key,value=value)
    return dict(cmd="phone",page="player")


def action(text):
    if text in {"go to the home page","go to the home screen","return to homepage","return to home","home screen போடு",
                "close all the apps","close all the apps and go home","close all apps and go to homepage",
                "close all", "close all apps", "close everything", "close all apps and go home",
                "close all tabs","எல்லாத்தையும் மூடு","எல்லாம் மூடு","ellathayum moodu","முகப்புக்கு போ"}:
        return {"cmd":"home"}
    for key, forms in POWER.items():
        if re.fullmatch(r"(?:(?:my |the )?(?:laptop|computer|pc|லேப்டாப்) )?(?:"+forms+
                        r")(?: (?:the |my )?(?:laptop|computer|pc|லேப்டாப்))?(?: செய்| பண்ணிடு)?",text):
            return dict(cmd="power",action=key)
    if text in {"reset aethvyr settings","restore aethvyr defaults"}:
        return dict(cmd="popup_confirm",action="reset")
    if re.search(r"(?:^| )(?:aethvyr|aethyr|aether|ஏத்விர்|ஏத்வயர்)(?: |$)",text):
        if text in {"change aethvyr settings","aethvyr settings open","aethvyr settings திற"}:
            return dict(cmd="phone",page="settings")
        if text in {"play with aethvyr","play in aethvyr","play this in aethvyr","play aethvyr"}:
            return dict(cmd="stream")
        return popup(text)
    for page, phrases in {"type":{"open keyboard","voice typing","type on tv","open type"},
                          "remote":{"open remote","show remote","remote control"},
                          "apps":{"show apps","open apps"},"laptop":{"open trackpad","open laptop controls"},
                          "live":{"open live screen","live screen"},"desktop":{"open desktop","desktop mode"}}.items():
        if text in phrases:
            return dict(cmd="phone",page=page)
    if text in {"what is the app","what the application is","what is this app","what app is this","what application is this","which app is this","what is the application",
                "what app is open","என்ன ஆப் இது","எந்த ஆப் இது","இது என்ன ஆப்"}:
        return dict(cmd="screen")
    if re.fullmatch(r"(?:(?:play|open|select|click) )?(?:the )?(?:this|that|it|highlighted|selected|focused|this one|that one|இதை|இத|அதை|அத|idha|itha|atha)(?: video| one| வீடியோ)?(?: போடு| podu| play| திற)?",text):
        return dict(cmd="tile",slot="selected")
    result = re.fullmatch(r"(?:play |open |select )?(?:the )?(first|second|third|முதல்|இரண்டாவது|மூன்றாவது) (?:video|result|வீடியோ)(?: போடு)?",text)
    if result:
        return dict(cmd="tile",slot={"முதல்":"first","இரண்டாவது":"second","மூன்றாவது":"third"}.get(result[1],result[1]))
    for key, forms in KEYS.items():
        if re.fullmatch(r"(?:go |move |press )?(?:"+forms+r")(?: போ| po)?",text):
            return dict(cmd="key",key=key)
    for key, forms in PLAYER.items():
        if text in forms.split("|"):
            return dict(cmd="media",action=key)
    speed = re.fullmatch(r"(?:set )?(?:playback )?speed (?:to )?([012])(?: (25|5|50|75))?x?",text)
    if speed:
        value = float(speed[1]+"."+(speed[2] or "0"))
        if .25 <= value <= 2:
            return dict(cmd="media",action="speed",value=value)
    words = text.split()
    values = [int(w) if w.isdecimal() else NUMBERS[w] for w in words if w.isdecimal() or w in NUMBERS]
    if values and any(w in words for w in ("forward","rewind","skip","பின்னோக்கி","முன்னாடி","back")):
        seconds = values[0] * (60 if any(w.startswith(("minute","நிமிட")) for w in words) else 1)
        if 0 < seconds <= 3600:
            return dict(cmd="media",action="seek",value=-seconds if {"back","rewind","பின்னோக்கி"} & set(words) else seconds)
    if text in {"volume","current volume","what is the volume","what s the volume","volume evlo","சத்தம் எவ்வளவு"}:
        return dict(cmd="volume",action="read")
    if text in {"unmute","sound on","sound thirumba podu","சத்தம் போடு","அன்மியூட்"}:
        return dict(cmd="volume",action="unmute")
    if values and any(w.startswith(("vol","sound","audio","sath","சத்த","வால்யூ","சவுண்")) for w in words):
        if len(values)!=1 or values[0]>100:
            return dict(cmd="clarify",answer="Choose one volume between 0 and 100.")
        return dict(cmd="volume",action="set",amount=values[0])

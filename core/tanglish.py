"""Small, model-free Tamil script to everyday Latin search spellings."""
import re
import unicodedata

VOWELS = dict(zip("அஆஇஈஉஊஎஏஐஒஓஔ", "a aa i ee u oo e e ai o o au".split()))
SIGNS = dict(zip("ாிீுூெேைொோௌ்", ["aa", "i", "ee", "u", "oo", "e", "e", "ai", "o", "o", "au", ""]))
BASE = dict(zip("கஙசஞடணதநபமயரலவழளறனஜஷஸஹஶ", "k n s n t n th n p m y r l v zh l r n j sh s h sh".split()))
DIGITS = str.maketrans("௦௧௨௩௪௫௬௭௮௯", "0123456789")
# Consonants often soften between vowels or after a nasal.
SOFT = {"க": "g", "ட": "d", "த": "dh", "ப": "b"}
WORDS = re.compile(r"[ஃஅ-ஹா-்ௗ]+")


def _word(match):
    text = match.group()
    result = []
    i = 0
    while i < len(text):
        c = text[i]
        if c not in BASE:
            result.append(VOWELS.get(c, "f" if c == "ஃ" else c))
            i += 1
            continue
        before = text[i-2:i] if i >= 2 else ""
        sign = text[i+1:i+2]
        sound = BASE[c]
        if c == "ச" and sign == "்" and text[i+2:i+3] == "ச":
            sound = "c"
        elif c == "ச" and before in {"ச்", "ஞ்"}:
            sound = "ch"
        elif c == "ற" and before in {"ற்", "ன்"}:
            sound = "tr" if before == "ற்" else "dr"
        elif c == "ஞ" and sign != "்":
            sound = "ny"
        elif c == "த" and sign == "்" and text[i+2:i+3] == "த":
            sound = "t"
        elif c == "ற" and sign == "்" and text[i+2:i+3] == "ற":
            sound = ""
        elif c == "ப" and i and text[i-1] == "ஃ":
            sound = ""
        elif i and sign != "்" and (text[i-1] != "்" or before in {"ங்", "ண்", "ந்", "ம்"}):
            sound = SOFT.get(c, sound)
        result.append(sound + SIGNS.get(sign, "a"))
        i += 1 + int(sign in SIGNS)
    return "".join(result)


def tanglish(text):
    """Convert Tamil runs only. Leave mixed English, numbers and spacing intact."""
    text = unicodedata.normalize("NFC", text).replace("ஸ்ரீ", "sri").replace("க்ஷ", "kஷ")
    return WORDS.sub(_word, text.translate(DIGITS))

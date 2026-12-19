"""Offline speech, command boundaries and asynchronous voice transport."""
import asyncio
import base64
import os
import wave
from unittest.mock import patch

import pytest

from core import voice
from core.input_protocol import InputError
from core.voice_intents import interpret


@pytest.mark.parametrize("phrase,action", [
    ("desktop காட்டு", "desktop"), ("open file explorer", "files"),
    ("app மாத்து", "switch"), ("கீழே ஸ்க்ரோல் பண்ணு", "scroll_down"),
    ("scroll up", "scroll_up"), ("files open பண்ணு", "files"),
    ("Netflix போடு", "open"), ("யூடியூப் போடு", "open"),
    ("சத்தம் கொஞ்சம் குறை", "quieter"), ("volume konjam kammi pannu", "quieter"),
    ("Could you turn it up a bit", "louder"), ("sound ah konjam korai", "quieter"),
    ("பெருசா காட்டு", "fullscreen"), ("பாட்டை நிறுத்து", "pause"),
    ("கொஞ்சம் rewind பண்ணு", "rewind"), ("play the video", "play"),
    ("play பண்ணு", "play"), ("கொஞ்சம் sound increase பண்ணு", "louder"),
    ("Can you switch to YouTube?", "open"), ("please pause this movie", "pause"),
    ("show me the laptop screen", "live"), ("சத்தம் கூட்டுங்க", "louder"),
])
def test_commands(phrase, action):
    assert interpret(phrase, lambda _: ("unknown", 0, 0))["action"] == action


@pytest.mark.parametrize("phrase", [
    "please shut down windows", "delete my files", "open https://example.org",
    "do not open YouTube", "Netflix வேண்டாம்", "volume up and down", "open netflix or youtube",
    "buy the movie", "open Netflix and then turn up the sound", "don't play", "order food",
])
def test_blocked_commands(phrase):
    assert not interpret(phrase, lambda _: ("play", 1, 1))


def test_search_and_semantic_confirmation():
    for text, query in [("YouTube la Tamil songs podu", "tamil songs"),
                        ("யூடியூப்ல இளையராஜா பாட்டு போடு", "இளையராஜா பாட்டு"),
                        ("play some Tamil music on YouTube", "tamil music")]:
        assert interpret(text, None) == dict(action="search", confirm=True, destination="youtube", query=query)
    assert not interpret("something unclear", lambda _: ("pause", .8, .01))
    assert not interpret("something unclear", lambda _: ("shutdown", .99, .99))
    assert interpret("freeze this for me", lambda _: ("pause", .85, .12)) == dict(action="pause", confirm=True)


def test_audio_boundaries_and_cancel():
    session = voice.VoiceSession(None)
    with pytest.raises(InputError):
        session.dispatch(dict(cmd="voice_data",pcm="YQ=="))
    session.dispatch(dict(cmd="voice_begin"))
    with pytest.raises(InputError):
        session.dispatch(dict(cmd="voice_data",pcm="!"))
    session.dispatch(dict(cmd="voice_begin"))
    for i in range(28):
        session.dispatch(dict(cmd="voice_data",pcm=base64.b64encode(bytes(8000)).decode()))
    with pytest.raises(InputError):
        session.dispatch(dict(cmd="voice_data",pcm="AAE="))
    assert not session.audio
    session.dispatch(dict(cmd="voice_cancel"))
    with pytest.raises(InputError):
        session.dispatch(dict(cmd="voice_finish",language="en",ticket="1"))


def test_no_stale_commands():
    async def run():
        replies = []
        async def send(reply):
            replies.append(reply)
        session = voice.VoiceSession(send)
        with patch.object(voice.worker, "predict", return_value={"action": "pause"}):
            assert session.dispatch(dict(cmd="voice_text", text="pause", ticket="1"))["accepted"]
            session.clear()
            await session.pending
        assert not replies and not voice.worker.busy
    asyncio.run(run())


@pytest.mark.skipif(not os.getenv("MOMTV_SPEECH_WAV"), reason="Supply a local mono 16 kHz WAV saying open Netflix")
def test_local_utterance():
    async def run():
        with wave.open(os.environ["MOMTV_SPEECH_WAV"]) as wav:
            raw = wav.readframes(112000)
        replies = []
        async def send(reply):
            replies.append(reply)
        session = voice.VoiceSession(send)
        session.dispatch(dict(cmd="voice_begin"))
        for i in range(0,len(raw),6144):
            session.dispatch(dict(cmd="voice_data",pcm=base64.b64encode(raw[i:i+6144]).decode()))
        assert session.dispatch(dict(cmd="voice_finish",language="auto",ticket="1"))["accepted"]
        await session.pending
        assert replies[0]["action"] == "open" and replies[0]["app"] == "netflix"
        assert replies[0]["ticket"] == "1"
    try:
        asyncio.run(run())
    finally:
        voice.worker.stop()


@pytest.mark.parametrize("phrase,action", [
    ("சத்தம் அதிகமாக இருக்கு", "quieter"),
    ("sound konjam korachu வை", "quieter"),
    ("வால்யூம் கொஞ்சம் கம்மி பண்ணுங்க", "quieter"),
    ("volume konjam kootunga", "louder"),
    ("எனக்கு கேக்கவே இல்ல", "louder"),
    ("ஒரு நிமிஷம் நிறுத்தி வை", "pause"),
    ("வீடியோவைக் கொஞ்சம் நிறுத்து", "pause"),
    ("konjam pause pannunga", "pause"),
    ("ப்ளே பண்ணுங்க", "play"),
    ("மீண்டும் ஓட விடு", "play"),
    ("screen perusa kaatu", "fullscreen"),
    ("make the video full screen", "fullscreen"),
    ("சப் டைட்டில் போடுங்க", "captions"),
    ("கொஞ்சம் முன்னாடி ஓட்டு", "forward"),
    ("konjam pinnadi ottu", "rewind"),
    ("பேக் போங்க", "back"),
    ("லேப்டாப் ஸ்கிரீன் காட்டு", "live"),
    ("நெட்ஃப்ளிக்ஸ் ஓபன் பண்ணுங்க", "open"),
    ("யூ டியூப் போட்டு குடு", "open"),
])
def test_colloquial(phrase, action):
    assert interpret(phrase, None)["action"] == action


@pytest.mark.parametrize("words,uncertain,expected", [
    ("சத்தம் குறை", False, None),
    ("இப்போது வணக்கம் டிவி சத்தம் குறை", False, None),
    ("வணக்கம் டிவி சத்தம் குறை", True, None),
    ("வணக்கம் டிவி சத்தம் குறை", False, "quieter"),
    ("வணக்கம் சவுண்டு கொஞ்சம் கம்மி பண்ணு", False, "quieter"),
    ("வணக்கம் டிவி சத்தத்தைக் கூட்ட வேண்டாம்", False, None),
    ("வணக்கம் டிவி சத்தத்தை குறைக்காதே", False, None),
    ("வணக்கம் டிவி யூடியூப் போடாதே", False, None),
    ("வணக்கம் டிவி பாட்டு போடு", False, "youtube_play"),
    ("வணக்கம் டிவி டெஸ்க்டாப் காட்டு", False, None),
    ("வணக்கம் டிவி யூடியூப் போடு", False, "open"),
    ("வணக்கம் டிவி ஒரு நிமிஷம் நிறுத்து", False, "pause"),
])
def test_wake_gate(words, uncertain, expected):
    from core.voice_model import Assistant
    from unittest.mock import Mock
    assistant = Assistant()
    assistant.tamil = Mock()
    assistant.tamil.transcribe.return_value = words, uncertain
    result = assistant.recognize("", bytes([0, 3]) * 8000, "wake")
    assert result.get("action") == expected
    assert assistant.speech is None and assistant.encoder is None


@pytest.mark.skipif(not os.getenv("MOMTV_TAMIL_WAV"), reason="Supply mono PCM16 16 kHz Tamil volume-down WAV")
def test_tamil_audio():
    from core.voice_model import Assistant
    with wave.open(os.environ["MOMTV_TAMIL_WAV"]) as audio:
        assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) == (1, 2, 16000)
        pcm = audio.readframes(112000)
    assistant = Assistant()
    assert assistant.recognize("", pcm, "auto")["action"] == "quieter"
    assert assistant.speech is None and assistant.encoder is None
    assert not assistant.recognize("", pcm, "wake").get("action")


@pytest.mark.parametrize("heard,expected", [
    ("கொஞ்சம் சத்தத்தைக் குறைன்", "quieter"),
    ("மறுபடியும் போடுங", "play"),
    ("மீடியோவை நிறுத்திவை", "pause"),
    ("கொஞ்சம் சத்தத்தைக் குறைக்காதே", None),
    ("மறுபடியும் போடாதே", None),
    ("சத்தத்தை மாற்று", None),
    ("சத்தம் கூட்ட வேண்டாம்", None),
    ("சத்தம் குறை nope", None),
    ("இது நல்ல படம்", None),
])
def test_approximation_requires_confirmation(heard, expected):
    from core.voice_intents import approximate_tamil
    assert approximate_tamil(heard) == ({"action": expected, "confirm": True} if expected else {})


def test_joined_spoken_words():
    assert interpret("படத்தைக் கொஞ்சம் பெருசாக காட்டு", None) == {"action": "fullscreen"}
    assert interpret("வீடியோவை நிறுத்திவை", None) == {"action": "pause"}


@pytest.mark.parametrize("phrase,query", [
    ("இளையராஜா பாடல்கள் போடு", "இளையராஜா பாடல்கள்"),
    ("YouTube la tamil songs podu", "tamil songs"),
    ("search YouTube for tamil cinema", "tamil cinema"),
    ("play Master on YouTube", "master"),
    ("தமிழ் செய்திகள்", "தமிழ் செய்திகள்"),
    ("open Vikram movie", "vikram movie"),
    ("youtube la ilayaraja songs play pannu", "ilayaraja songs"),
])
def test_voice_search_without_remote(phrase, query):
    from core.voice_intents import assistant_request
    for unsure in (False, True):
        result = assistant_request(phrase, lambda _: ("", 0, 0), uncertain=unsure)
        assert result == dict(action="search" if phrase.startswith("search ") else "youtube_play", query=query, destination="youtube", confirm=unsure)


def test_voice_private_and_unsupported_requests_never_become_searches():
    from core.voice_intents import assistant_request
    for words in ["delete files", "pin 12345", "https://example.org", "Netflix வேண்டாம்",
                  "volume up and down", "password", "வணக்கம்", "1234567890"]:
        assert not assistant_request(words, lambda _: ("", 0, 0))
    assert not assistant_request("அது நல்ல படம்", lambda _: ("", 0, 0), wake=True)
    assert assistant_request("open local videos", None) == {"action":"local"}


@pytest.mark.parametrize("phrase", [
    "அடுத்தது போடு", "அடுத்த பாட்டு போடு", "next video", "next one",
    "adutha paatu podu", "படுத்தது போடு", "அடுத்த பாட்டு கோடு", "படுத்ததுபோடு", "அடுத்தது போோடு",
])
def test_next_does_not_search(phrase):
    from core.voice_intents import assistant_request
    assert assistant_request(phrase, lambda _: ('', 0, 0), wake=True) == {"action": "next"}


def test_continuous_tamil_playback():
    from core.voice_intents import assistant_request
    for phrase in ["இளையராஜா பாட்டு போடு", "இளையராஜா பாட்டுப் போடு"]:
        assert assistant_request(phrase, lambda _: ('', 0, 0), wake=True) == {
            "action": "youtube_play", "destination": "youtube", "query": "இளையராஜா பாட்டு", "confirm": False}

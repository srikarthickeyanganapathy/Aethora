"""Small offline speech and sentence encoders. Imported only by the voice worker."""
from pathlib import Path
import os
import sys

import numpy as np
from tokenizers import Tokenizer

ROOT = Path(__file__).resolve().parents[1]
PACK = (ROOT if getattr(sys, "frozen", False) else ROOT / "build") / "voice"


def mel_filters():
    # Slaney scale, 80 triangular filters and area normalization.
    high = 15 + np.log(8) * 27 / np.log(6.4)
    mel = np.linspace(0, high, 82)
    hz = np.where(mel <= 15, mel * (1000 / 15), 1000 * np.exp((mel - 15) * np.log(6.4) / 27))
    delta = np.diff(hz)[:, None]
    ramp = hz[:, None] - np.arange(201) * 40
    weights = np.maximum(0, np.minimum(-ramp[:-2] / delta[:-1], ramp[2:] / delta[1:]))
    return (weights * (2 / (hz[2:] - hz[:-2]))[:, None]).astype(np.float32)


class Speech:
    def __init__(self):
        import ctranslate2
        folder = PACK / "small"
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.model = ctranslate2.models.Whisper(str(folder), device="cpu", compute_type="int8",
                                               intra_threads=2 if (os.cpu_count() or 1) >= 6 else 1,
                                               inter_threads=1)
        self.filters = mel_filters()
        self.window = np.hanning(401)[:-1].astype(np.float32)
        self.storage = ctranslate2.StorageView

    def transcribe(self, pcm, language):
        self.uncertain = True
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        if samples.size < 4000 or np.max(np.abs(samples)) < .009:
            return ""
        # Use only the short utterance and a small silent tail, not a 30-second buffer.
        samples = np.pad(samples, (0, 48000))
        frames = np.lib.stride_tricks.sliding_window_view(np.pad(samples, 200, mode="reflect"), 400)[::160][:-1]
        spectrum = np.abs(np.fft.rfft(frames * self.window)) ** 2
        mel = np.log10(np.maximum(1e-10, self.filters @ spectrum.T))
        features = ((np.maximum(mel, mel.max()-8) + 4) / 4).astype(np.float32)
        encoded = self.model.encode(self.storage.from_array(np.ascontiguousarray(features[None])))
        if language == "auto":
            scores = dict(self.model.detect_language(encoded)[0])
            language = "en" if scores.get("<|en|>", 0) > max(.45, scores.get("<|ta|>", 0)) else "ta"
        prompt = [self.tokenizer.token_to_id("<|" + s + "|>")
                  for s in ("startoftranscript", language, "transcribe", "notimestamps")]
        result = self.model.generate(encoded, [prompt], beam_size=2, max_length=64, no_repeat_ngram_size=4,
                                     return_scores=True, return_no_speech_prob=True)[0]
        if result.no_speech_prob > .82 or result.scores[0] < -1.6:
            return ""
        self.uncertain = result.scores[0] < -.7 or result.no_speech_prob > .35
        return self.tokenizer.decode(result.sequences_ids[0]).strip()[:180]


class Encoder:
    def __init__(self):
        import onnxruntime as rt
        folder = PACK / "intent"
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=80)
        options = rt.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.enable_mem_pattern = False
        providers = ["CPUExecutionProvider"]
        device = os.getenv("MOMTV_VOICE_DML_DEVICE", "")
        if device.isdecimal() and "DmlExecutionProvider" in rt.get_available_providers():
            providers.insert(0, ("DmlExecutionProvider", {"device_id": int(device)}))
        path = str(folder / "model_quint8_avx2.onnx")
        try:
            self.model = rt.InferenceSession(path, options, providers=providers)
        except Exception:
            self.model = rt.InferenceSession(path, options, providers=["CPUExecutionProvider"])

    def embed(self, text):
        row = self.tokenizer.encode(text)
        data = {"input_ids": [row.ids], "attention_mask": [row.attention_mask], "token_type_ids": [row.type_ids]}
        output = self.model.run(None, {k: np.asarray(v, dtype=np.int64) for k, v in data.items()})[0]
        vector = output[0].mean(axis=0)
        return vector / max(np.linalg.norm(vector), 1e-9)


class Assistant:
    def __init__(self):
        self.tamil = None
        self.speech = None
        self.encoder = None

    def semantic(self, text):
        from core.voice_intents import EXAMPLES
        if not self.encoder:
            self.encoder = Encoder()
            keys = [key for key, group in EXAMPLES.items() for _ in group.split("|")]
            vectors = np.load(PACK / "intent/examples.npy", allow_pickle=False)
            self.rows = list(zip(keys, vectors, strict=True))
        vector = self.encoder.embed(text)
        scores = {}
        for key, example in self.rows:
            scores[key] = max(scores.get(key, -1), float(example @ vector))
        first, second = sorted(scores, key=scores.get, reverse=True)[:2]
        return first, scores[first], scores[first]-scores[second]

    def listen(self, pcm, language):
        """Foreground listening accepts short TV requests. Never guess from ambient chatter."""
        from core.voice_intents import assistant_request, normalize, _match
        if language == "hands_en":
            if not self.speech:
                self.speech = Speech()
            text = self.speech.transcribe(pcm, "en")
            unsure = self.speech.uncertain
        else:
            from core.tamil_speech import TamilSpeech
            if not self.tamil:
                self.tamil = TamilSpeech(PACK / "indic")
            text, unsure = self.tamil.transcribe(pcm)
        words = normalize(text)
        greeted = words.startswith("வணக்கம் ")
        if language == "wake" and not greeted:
            return {"heard": ""}
        if not words or unsure or ("வணக்கம்" in words and not greeted):
            return {"heard": ""}
        if greeted:
            words = words.removeprefix("வணக்கம் ").removeprefix("டிவி ").removeprefix("டி வி ")
        if words in {"stop listening", "நிறுத்திக்கோ", "கேட்பதை நிறுத்து", "மைக் ஆஃப்", "மைக் ஆப்"}:
            return {"heard": text, "action": "stop_listening"}
        cmd = assistant_request(words, lambda _: ("",0,0), wake=True)
        if len(words.split()) > 12 or cmd.get("confirm") or cmd.get("action") not in {
                "next", "open", "search", "youtube_play", "play", "pause", "mute", "louder",
                "quieter", "fullscreen", "captions", "rewind", "forward", "back", "home"}:
            return {"heard": text}
        if not greeted and cmd["action"] in {"open", "search", "youtube_play"} and not _match(
                r"open|play|search|find|போடு|போடுங்க|ஓபன்|திற|தேடு|பிளே|ப்ளே|podu|போட்டு|பண்ணு", words):
            return {"heard": text}
        return {"heard": text, **cmd}

    def recognize(self, text, pcm, language):
        from core.voice_intents import interpret, normalize, BLOCK, approximate_tamil, assistant_request
        if not pcm:
            return {"heard": text, **assistant_request(text, self.semantic)}
        samples = np.frombuffer(pcm, dtype="<i2")
        if samples.size < 4000 or np.max(np.abs(samples.astype(np.int32))) < 295:
            return {"heard": ""}
        if language in {"wake", "hands", "hands_en"}:
            return self.listen(pcm, language)
        if language != "en":
            from core.tamil_speech import TamilSpeech
            if self.tamil is None:
                self.tamil = TamilSpeech(PACK / "indic")
            tamil, uncertain = self.tamil.transcribe(pcm)
            words = normalize(tamil)
            if BLOCK.search(words):
                return {"heard": tamil}

            def no_model(_):
                return "", 0, 0

            direct = interpret(tamil, no_model) or approximate_tamil(tamil)
            if direct or language == "ta":
                command = assistant_request(tamil, self.semantic, uncertain=uncertain, known=direct)
                return {"heard": tamil, **command}
        if self.speech is None:
            self.speech = Speech()
        text = self.speech.transcribe(pcm, language)
        command = interpret(text, self.semantic)
        if language == "auto" and not command and tamil:
            # Keep the more useful Tamil transcript when both decoders need help.
            if not text or any("஀" <= ch <= "௿" for ch in text):
                return {"heard": tamil, **assistant_request(tamil, self.semantic, uncertain=uncertain)}
        command = assistant_request(text, self.semantic, uncertain=self.speech.uncertain, known=command)
        return {"heard": text, **command}

"""Tamil CTC decoding for short 16 kHz commands, entirely local."""
import json
import os

import numpy as np


class TamilSpeech:
    def __init__(self, folder):
        import onnxruntime as rt
        options = rt.SessionOptions()
        options.intra_op_num_threads = 2 if (os.cpu_count() or 1) >= 6 else 1
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.enable_cpu_mem_arena = False
        self.encoder, self.decoder = [
            rt.InferenceSession(str(folder / name), options, providers=["CPUExecutionProvider"])
            for name in ("encoder.onnx", "ctc_decoder.onnx")]
        vocab = json.loads((folder / "languages.json").read_text(encoding="utf8"))["ta"]
        self.ids, self.tokens = vocab["ids"], vocab["tokens"]
        self.filters = np.fromfile(folder / "mel_filters.f32", dtype="<f4").reshape(257, 80)
        self.window = np.pad(np.hanning(400), 56).astype(np.float32)

    def transcribe(self, pcm):
        samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        if samples.size < 4000 or np.max(np.abs(samples)) < .009:
            return "", True
        samples[1:] -= .97 * samples[:-1]
        frames = np.lib.stride_tricks.sliding_window_view(np.pad(samples, 256, mode="reflect"), 512)[::160]
        power = np.abs(np.fft.rfft(frames * self.window)) ** 2
        mel = np.log(power @ self.filters + 2**-24)
        features = (mel - mel.mean(0)) / (mel.std(0, ddof=1) + 1e-5)
        length = np.array([len(features)], dtype=np.int64)
        encoded = self.encoder.run(None, {"audio_signal": np.ascontiguousarray(features.T[None], dtype=np.float32),
                                          "length": length})[0]
        logits = self.decoder.run(None, {"encoder_output": encoded})[0][0][:, self.ids]
        best = logits.argmax(axis=1)
        keep = (best != len(self.tokens)-1) & (best != np.r_[-1, best[:-1]])
        if not keep.any():
            return "", True
        probs = 1 / np.exp(logits[keep] - logits[keep].max(axis=1, keepdims=True)).sum(axis=1)
        text = "".join(self.tokens[i] for i in best[keep]).replace("▁", " ").strip()
        return text[:180], bool(probs.mean() < .72 or "<unk>" in text)

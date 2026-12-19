"""Fetch and verify the offline voice pack during a build, never at runtime."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1, sha256
from pathlib import Path
from urllib.request import urlopen
from shutil import copyfileobj

PACK = Path(__file__).resolve().parents[1] / "build" / "voice"
MODELS = {
    "indic": ("manasdutta04/indic-conformer-600m-multilingual-onnx",
              "93912cbd2a0e7e82a695763ca54edb18c3ece917", {
        "encoder.onnx": "3774237363aeeaa787cbc6ca365fb518d1497b711520a4a0ea42ef1f765ca9d8",
        "ctc_decoder.onnx": "9b79abea81daf271e77fcc0e24c9fb76f79e50323d771e1bb6049c972c18f6ea",
        "languages.json": "10711a9552a2d0294668ee9faa8a4ce38803db48234010251b5ea24f0d4b7ac2",
        "mel_filters.f32": "9d90b10b095f8eeddbd9366a4b341867bc04cecbb8486637e653fdabe86e0598",
    }),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120", {
        "config.json": "e5047537059bd8f182d9ca64c470201585015187",
        "tokenizer.json": "7818adb6de9fa3064d3ff81226fdd675be1f6344",
        "vocabulary.txt": "c9074644d9d1205686f16d411564729461324b75",
        "model.bin": "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671",
    }),
    "intent": ("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
               "e8f8c211226b894fcb81acc59f3b34ba3efd5f42", {
        "onnx/model_quint8_avx2.onnx": "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f",
        "tokenizer.json": "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8",
    })
}


def digest(path, expected):
    h = sha256() if len(expected) == 64 else sha1(f"blob {path.stat().st_size}\0".encode())
    with path.open("rb") as stream:
        while data := stream.read(1048576):
            h.update(data)
    return h.hexdigest()


def prepare(entry):
    folder, name, expected = entry
    model, rev, _ = MODELS[folder]
    target = PACK / folder / Path(name).name
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or digest(target, expected) != expected:
        temp = target.with_suffix(".part")
        with urlopen(f"https://huggingface.co/{model}/resolve/{rev}/{name}", timeout=90) as stream:
            with temp.open("wb") as out:
                copyfileobj(stream, out)
        if digest(temp, expected) != expected:
            raise ValueError(f"Checksum mismatch for {name}")
        temp.replace(target)
    print("Verified", target.name)


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(prepare, [(k, n, h) for k, (_, _, files) in MODELS.items() for n, h in files.items()]))

    import sys
    import os
    sys.path.insert(0, str(PACK.parents[1]))
    os.environ.pop("MOMTV_VOICE_DML_DEVICE", None)
    from core.voice_intents import EXAMPLES
    from core.voice_model import Encoder, np
    encoder = Encoder()
    vectors = [encoder.embed(example) for group in EXAMPLES.values() for example in group.split("|")]
    np.save(PACK / "intent/examples.npy", np.stack(vectors), allow_pickle=False)

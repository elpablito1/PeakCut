"""The speech-to-text models, downloaded once each. A model can hear one language or several; for a language that
more than one downloaded model hears, the admin picks which one is used (Settings -> Speech models).

English comes first and by itself, the first time it is needed (about 480 MB). The others are only downloaded when
someone asks for them, from Settings -> Speech models or when adding a video in that language. To add a model, add
a row to MODELS (and its languages to LANGS): any NVIDIA NeMo transducer model exported for sherpa-onnx works.

A model is unpacked next to where it will live and moved into place only when it is whole, so a download that was
cut off can never leave half a model behind. When a model's fingerprint (SHA-256) is known, the downloaded file is
checked against it before anything is unpacked. (python -m studio.fetch_model [language or model] gets one ahead
of time.)"""
import hashlib
import json
import shutil
import ssl
import sys
import tarfile
import threading
import time
import urllib.request

from . import config, safe

_SHERPA = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"

# The spoken languages PeakCut can hear, with a model for each (in the order they are listed on the pages).
LANGS = {"en": "English", "ar": "Arabic", "ru": "Russian", "es": "Spanish", "fr": "French", "de": "German",
         "it": "Italian", "pt": "Portuguese", "nl": "Dutch", "pl": "Polish", "uk": "Ukrainian", "cs": "Czech",
         "sk": "Slovak", "ro": "Romanian", "hu": "Hungarian", "bg": "Bulgarian", "hr": "Croatian", "sl": "Slovenian",
         "sv": "Swedish", "da": "Danish", "fi": "Finnish", "et": "Estonian", "lv": "Latvian", "lt": "Lithuanian",
         "el": "Greek", "mt": "Maltese"}
_EU25 = ("bg", "hr", "cs", "da", "nl", "en", "et", "fi", "fr", "de", "el", "hu", "it", "lv", "lt", "mt", "pl", "pt",
         "ro", "sk", "sl", "es", "sv", "ru", "uk")


def _row(name, folder, url, size, langs, note, credit, sha=""):
    return {"name": name, "folder": folder, "url": url, "size": size, "langs": tuple(langs), "note": note,
            "credit": credit, "sha": sha}


# model -> what it is. The folder name must also be the one folder inside the downloaded .tar.bz2. sha: the
# archive's SHA-256 fingerprint, or "" when it is not checked. For a language several models hear, the first one
# downloaded in this order is used unless the admin picks another: the ones made for that language come first.
MODELS = {
    "parakeet-en": _row("Parakeet English", config.ASR_MODEL_NAME, _SHERPA + config.ASR_MODEL_NAME + ".tar.bz2", 480,
                        ["en"], "The most accurate for English. Always here.", "Parakeet TDT 0.6b v2 by NVIDIA (CC-BY-4.0)"),
    "fastconformer-ar": _row("FastConformer Arabic", config.ASR_MODEL_AR, config.ASR_MODEL_AR_URL, 107, ["ar"],
                             "Modern Standard Arabic and everyday dialects.", "FastConformer Arabic by NVIDIA (CC-BY-4.0)",
                             config.ASR_MODEL_AR_SHA256),
    "gigaam-v3-ru": _row("GigaAM v3 Russian", "sherpa-onnx-nemo-transducer-giga-am-v3-russian-2025-12-16",
                         _SHERPA + "sherpa-onnx-nemo-transducer-giga-am-v3-russian-2025-12-16.tar.bz2", 167, ["ru"],
                         "The newest and most accurate for Russian.", "GigaAM v3 by SberDevices (MIT)", "20a439491904b839f35eb8efaa3d99cbfaaad0c6dcba22d06ff218bb0056772d"),
    "gigaam-v2-ru": _row("GigaAM v2 Russian", "sherpa-onnx-nemo-transducer-giga-am-v2-russian-2025-04-19",
                         _SHERPA + "sherpa-onnx-nemo-transducer-giga-am-v2-russian-2025-04-19.tar.bz2", 172, ["ru"],
                         "The previous version, for Russian.", "GigaAM v2 by SberDevices (MIT)",
                         "6c4bec4c4a70961fc4ec583bf5506089480a9a649c1816ef96b6e4fb8338cd71"),
    "fastconformer-pt": _row("FastConformer Portuguese", "sherpa-onnx-nemo-transducer-stt_pt_fastconformer_hybrid_large_pc-int8",
                             _SHERPA + "sherpa-onnx-nemo-transducer-stt_pt_fastconformer_hybrid_large_pc-int8.tar.bz2", 107,
                             ["pt"], "Made for Portuguese, with punctuation and capital letters. Small.",
                             "FastConformer Portuguese by NVIDIA (CC-BY-4.0)", "870714949ac14c5a81a14e9f87f3e5e1bc81b127e23daff40c935de690a91bd2"),
    "parakeet-25": _row("Parakeet 25 languages", "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8",
                        _SHERPA + "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2", 487, _EU25,
                        "One model for 25 European languages, with punctuation and capital letters.",
                        "Parakeet TDT 0.6b v3 by NVIDIA (CC-BY-4.0)", "1495e91b59d7fc53ddca91f3431758ec99f8fa253fdb0e1e851be0f72b14b0f9"),
    "parakeet-en-small": _row("Parakeet English small", "sherpa-onnx-nemo-parakeet_tdt_transducer_110m-en-36000-int8",
                              _SHERPA + "sherpa-onnx-nemo-parakeet_tdt_transducer_110m-en-36000-int8.tar.bz2", 108, ["en"],
                              "About 5 times smaller and faster, a little less accurate. For a slow computer.",
                              "Parakeet TDT 110m by NVIDIA (CC-BY-4.0)", "f628312e9fdf8686374cb01a69425c41732529d540860311f16f37cbc32cfe9b"),
}
DEFAULT = "en"                 # the language a video is in unless another is chosen
DEFAULT_MODEL = "parakeet-en"  # always kept
WAIT = 60   # seconds of silence from the connection before giving up, so a stalled download cannot hang everything

_locks = {m: threading.Lock() for m in MODELS}
state = {m: {"doing": False, "percent": 0, "error": ""} for m in MODELS}


class WrongFile(Exception):
    """The downloaded file is not the one expected: its fingerprint does not match."""


# ---------------------------------------------------------------- languages: which model hears each one
def known(lang) -> bool:
    return lang in LANGS


def label(lang) -> str:
    return LANGS.get(lang, str(lang))


def candidates(lang) -> list:
    """The models that hear this language, best first."""
    return [m for m, row in MODELS.items() if lang in row["langs"]]


def _choice_file():
    return config.MODELS_DIR / "choice.json"


def choices() -> dict:
    """language -> model, as picked by the admin."""
    try:
        got = json.loads(_choice_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def choose(lang: str, model: str) -> None:
    """Use this (downloaded) model for this language from now on."""
    if model not in candidates(lang):
        raise ValueError(f"{MODELS.get(model, {}).get('name', model)} doesn't hear {label(lang)}.")
    if not model_ready(model):
        raise ValueError(f"Download {MODELS[model]['name']} first.")
    picked = {k: v for k, v in choices().items() if k in LANGS and v in MODELS}
    picked[lang] = model
    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _choice_file().with_suffix(".tmp")
    tmp.write_text(json.dumps(picked), encoding="utf-8")
    tmp.replace(_choice_file())


def model_for(lang: str = DEFAULT) -> str:
    """The model that hears this language: the one picked for it if it is here, else the first one here, else the
    first one there is (the one to download)."""
    cands = candidates(lang) or [DEFAULT_MODEL]
    picked = choices().get(lang)
    if picked in cands and model_ready(picked):
        return picked
    return next((m for m in cands if model_ready(m)), cands[0])


def folder(lang: str = DEFAULT):
    return model_folder(model_for(lang))


def ready(lang: str = DEFAULT) -> bool:
    """Can this language be heard here: is a model for it downloaded?"""
    return model_ready(model_for(lang))


def status(lang: str) -> str:
    """'ready', 'downloading' or 'missing'."""
    return model_status(model_for(lang))


def ensure(lang: str = DEFAULT, start: bool = True) -> None:
    """Make sure a model for this language is on this computer, downloading it if it is not. One download per model
    at a time: anything else that needs it meanwhile waits for it here. With start=False nothing new is downloaded:
    this only waits for a download that is already running, and says so if the model is not there."""
    m = model_for(lang)
    if model_ready(m):
        return
    if not start:
        while state[m]["doing"] and not model_ready(m):
            time.sleep(1)
        if model_ready(m):
            return
        raise RuntimeError(f"{label(lang)} needs its speech model, which isn't on this computer yet. "
                           "Add it in Settings → Speech models (an admin can do this), then try again.")
    with _locks[m]:
        if not model_ready(m):
            _fetch(m)


# ---------------------------------------------------------------- models: download and delete
def model_folder(model: str):
    return config.MODELS_DIR / MODELS[model]["folder"]


def model_ready(model: str) -> bool:
    """Is the whole model there: the word list and all three parts?"""
    d = model_folder(model)
    if not (d / "tokens.txt").is_file():
        return False
    return all(any(d.glob(f"{part}*.onnx")) for part in ("encoder", "decoder", "joiner"))


def model_status(model: str) -> str:
    return "ready" if model_ready(model) else "downloading" if state[model]["doing"] else "missing"


def resolve(name: str):
    """A model asked for by its own name or by a language it hears; None if neither."""
    return name if name in MODELS else model_for(name) if known(name) else None


def _ssl_context() -> ssl.SSLContext:
    """Use the computer's own certificates and certifi's bundle too, so HTTPS works even when the system store is missing roots."""
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
    except (ImportError, OSError):
        pass
    return ctx


def _save(model: str, dest) -> str:
    """Save the archive to dest, giving up if the connection goes quiet for WAIT seconds. Returns its SHA-256."""
    st, digest = state[model], hashlib.sha256()
    with urllib.request.urlopen(MODELS[model]["url"], timeout=WAIT, context=_ssl_context()) as r, open(dest, "wb") as f:
        total, got = int(r.headers.get("Content-Length") or 0), 0
        while chunk := r.read(1 << 20):
            f.write(chunk)
            digest.update(chunk)
            got += len(chunk)
            if total > 0:
                st["percent"] = min(99, got * 100 // total)
    return digest.hexdigest()


def _fetch(model: str):
    row = MODELS[model]
    name, size, want, title = row["folder"], row["size"], row["sha"], row["name"]
    st = state[model]
    st.update(doing=True, percent=0, error="")
    print(f"\n  Downloading the {title} speech model (one time, about {size} MB)...\n", flush=True)
    config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tmp, part = config.MODELS_DIR / f"speech-model-{model}.tar.bz2", config.MODELS_DIR / f"speech-model-{model}.unpacking"
    try:
        got_sha = _save(model, tmp)
        if want and got_sha != want:
            raise WrongFile(f"its fingerprint (SHA-256) is {got_sha}, but PeakCut expects {want}")
        shutil.rmtree(part, ignore_errors=True)
        part.mkdir()
        with tarfile.open(tmp, "r:bz2") as t:
            for m in t.getmembers():  # only plain files and folders that stay inside the unpacking folder
                if (m.isfile() or m.isdir()) and not m.name.startswith(("/", "..")) and ".." not in m.name.split("/"):
                    t.extract(m, part)
        got = part / name
        if not got.is_dir():
            raise OSError("the download did not contain the model")
        shutil.rmtree(model_folder(model), ignore_errors=True)        # a half-finished one from before
        got.rename(model_folder(model))
        st["percent"] = 100
        print(f"  {title} speech model ready.\n", flush=True)
    except WrongFile as e:
        st["error"] = f"The downloaded file is not the expected one: {e}."
        raise RuntimeError(f"PeakCut downloaded the {title} speech model, but the file is not the one it expects, "
                           "so it was not used: it may have been changed or damaged on the way. Nothing was unpacked. "
                           "Try again later. If a different download address was set (a mirror), it must hold the very "
                           f"same file. Details: {e}.") from e
    except Exception as e:  # noqa: BLE001
        st["error"] = safe.friendly(e, 200)
        raise RuntimeError(f"PeakCut couldn't download its {title} speech model (about {size} MB, needed once). "
                           "Check the internet connection and free disk space, then try again, or run "
                           f"python -m studio.fetch_model {model} to see what goes wrong. What it reported: {st['error']}") from e
    finally:
        st["doing"] = False
        tmp.unlink(missing_ok=True)
        shutil.rmtree(part, ignore_errors=True)


def start(model: str) -> None:
    """Begin downloading in the background (from the pages); progress is in state[model]."""
    if model_ready(model) or state[model]["doing"]:
        return
    state[model].update(doing=True, percent=0, error="")    # shown as downloading straight away

    def run():
        try:
            with _locks[model]:
                if not model_ready(model):
                    _fetch(model)
        except Exception:  # noqa: BLE001 - the reason is kept in state[model]["error"]
            pass
        finally:
            state[model]["doing"] = False
    threading.Thread(target=run, daemon=True, name=f"fetch-{model}").start()


def remove(model: str) -> None:
    """Delete a downloaded model to free the space. Parakeet English stays: it is what PeakCut uses by default."""
    from . import transcribe
    title = MODELS[model]["name"]
    if model == DEFAULT_MODEL:
        raise ValueError(f"The {title} speech model is always kept.")
    with _locks[model]:
        if state[model]["doing"]:
            raise RuntimeError(f"The {title} speech model is still downloading.")
        if not transcribe.unload(model):
            raise RuntimeError(f"The {title} speech model is being used right now. Try again when the videos "
                               "in its languages are done.")
        try:
            shutil.rmtree(model_folder(model))
        except FileNotFoundError:
            pass
        except OSError as e:
            raise RuntimeError(f"Couldn't delete the {title} speech model: {e}") from e
        state[model].update(percent=0, error="")


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else DEFAULT
    model = resolve(name)
    if not model:
        raise SystemExit(f"Unknown language or model {name!r}. Languages: {', '.join(LANGS)}. Models: {', '.join(MODELS)}")
    if model_ready(model):
        print(f"{MODELS[model]['name']} speech model already present.")
        return
    with _locks[model]:
        _fetch(model)


if __name__ == "__main__":
    main()

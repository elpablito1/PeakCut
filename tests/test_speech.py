"""Speech models for other spoken languages (Arabic first): downloading one only when asked, removing it, choosing
the language for a video or a creator, Arabic words, and the second machine never using the wrong language's model.
Runs against the code directly, with its own empty data folder; nothing is downloaded."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

os.environ["PEAKCUT_DATA"] = tempfile.mkdtemp(prefix="pc-speech-")
os.environ.pop("PEAKCUT_MODELS", None)          # models are made and removed: only ever inside this test's folder
os.environ.update(DATABASE_URL="", PEAKCUT_ACCOUNTS="0", PEAKCUT_FETCH_MODEL="0", PEAKCUT_AI_KEY="", PEAKCUT_AI_KEY_FILE="",
                  PEAKCUT_PUBLIC_URL="http://127.0.0.1:8765")
sys.path.insert(0, ".")
from fastapi.testclient import TestClient  # noqa: E402

from studio import brain, config, creators, db, fetch_model, jobs, live, server, transcribe  # noqa: E402

db.init()
fails = []
BASE = "http://127.0.0.1:8765"
ORIGIN = {"Origin": BASE}
c = TestClient(server.app, base_url=BASE, follow_redirects=False)


def check(name, got, want=True):
    ok = want(got) if callable(want) else got == want
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   got {ascii(got)}"))
    ok or fails.append(name)


assert str(config.MODELS_DIR).startswith(os.environ["PEAKCUT_DATA"]), "the test must only touch its own folder"
downloads = []


def archive(name):
    """A tiny stand-in for the real archive: the right folder name, the four files."""
    src = Path(tempfile.mkdtemp(prefix="pc-tar-")) / name
    src.mkdir()
    for n in ("tokens.txt", "encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx"):
        (src / n).write_bytes(b"model")
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:bz2") as t:
        t.add(src, arcname=name)
    return out.getvalue()


ARCHIVES = {k: archive(m["folder"]) for k, m in fetch_model.MODELS.items()}
tampered = set()      # models whose download is swapped for a different file


class Answer(io.BytesIO):
    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}


def fake_open(url, timeout=None, context=None):
    downloads.append(url)
    model = next(k for k, m in fetch_model.MODELS.items() if m["url"] == url)
    return Answer(ARCHIVES[model] + (b"changed" if model in tampered else b""))


# ---- the list of models, and where Arabic comes from
AR, EN, RU2, RU3, EU = "fastconformer-ar", "parakeet-en", "gigaam-v2-ru", "gigaam-v3-ru", "parakeet-25"
check("English, Arabic and Russian are known", all(fetch_model.known(x) for x in ("en", "ar", "ru")), True)
check("every model but English has its archive checked by its fingerprint",
      [k for k, m in fetch_model.MODELS.items() if k != EN and not re.fullmatch(r"[0-9a-f]{64}", m["sha"])], [])
check("every model hears only languages PeakCut lists", [k for k, m in fetch_model.MODELS.items() if not set(m["langs"]) <= set(fetch_model.LANGS)], [])
check("every language has a model", [x for x in fetch_model.LANGS if not fetch_model.candidates(x)], [])
check("each model has its own folder", len({m["folder"] for m in fetch_model.MODELS.values()}), len(fetch_model.MODELS))
check("Arabic is downloaded from its own address, not English's", fetch_model.MODELS[AR]["url"] != fetch_model.MODELS[EN]["url"], True)
check("Arabic's address names one fixed version of the file, not the latest",
      fetch_model.MODELS[AR]["url"], lambda u: "/resolve/main/" not in u and re.search(r"/resolve/[0-9a-f]{40}/", u))
mirror = subprocess.run([sys.executable, "-c", "from studio import fetch_model as f; m = f.MODELS['fastconformer-ar']; print(m['url']); print(m['sha'])"],
                        env={**os.environ, "PEAKCUT_ASR_MODEL_AR_URL": "https://mirror.example/ar.tar.bz2"},
                        capture_output=True, text=True).stdout.split()
check("a mirror set with PEAKCUT_ASR_MODEL_AR_URL is used, and still checked against the same fingerprint",
      mirror, ["https://mirror.example/ar.tar.bz2", fetch_model.MODELS[AR]["sha"]])
# From here on the stand-in archives are "the real files": their fingerprints are the ones expected.
for k in fetch_model.MODELS:
    fetch_model.MODELS[k]["sha"] = hashlib.sha256(ARCHIVES[k]).hexdigest()
fetch_model.urllib.request.urlopen = fake_open
check("each language has its own folder", fetch_model.folder("ar") != fetch_model.folder("en"), True)
check("nothing is here to begin with", (fetch_model.status("en"), fetch_model.status("ar")), ("missing", "missing"))

# ---- Arabic is never downloaded unless someone asks
try:
    fetch_model.ensure("ar", start=False)
    said = ""
except RuntimeError as e:
    said = str(e)
check("a video needing Arabic says what to do instead of downloading", ("Speech models" in said, downloads), (True, []))
try:
    transcribe._new("ar", AR)
    said = ""
except RuntimeError as e:
    said = str(e)
check("...and so does loading the model for transcribing", ("Speech models" in said, downloads), (True, []))

# ---- the routes: list, download, remove
r = c.get("/api/speech").json()["models"]
check("the page lists every model with its size and languages", [(m["id"], m["state"], m["size_mb"] > 0, bool(m["langs"])) for m in r],
      [(k, "missing", True, True) for k in fetch_model.MODELS])
check("an unknown language is refused", c.post("/api/speech/xx", headers=ORIGIN).status_code, 400)
check("another website cannot start a download", c.post("/api/speech/ar", headers={"Origin": "https://evil.example"}).status_code, 403)
check("...and nothing was downloaded", downloads, [])
tampered.add(AR)         # the file at the address was changed: it must not be unpacked
try:
    fetch_model.ensure("ar")
    said = ""
except RuntimeError as e:
    said = str(e)
check("a downloaded file with the wrong fingerprint is refused, in plain words",
      ("not the one it expects" in said and "Nothing was unpacked" in said, fetch_model.ready("ar")), (True, False))
check("...it says which fingerprint it got and which it expected", fetch_model.MODELS[AR]["sha"] in said and "SHA-256" in said, True)
check("...the reason is shown on the Speech models page", "not the expected one" in fetch_model.state[AR]["error"], True)
check("...and nothing is left behind", sorted(p.name for p in config.MODELS_DIR.iterdir()) if config.MODELS_DIR.exists() else [], [])
tampered.clear()
downloads.clear()
check("the owner can start the Arabic download", c.post("/api/speech/ar", headers=ORIGIN).status_code, 200)
for _ in range(100):
    if fetch_model.status("ar") == "ready":
        break
    time.sleep(0.05)
check("Arabic arrives whole, in its own folder", (fetch_model.ready("ar"), sorted(p.name for p in fetch_model.folder("ar").iterdir())),
      (True, ["decoder.int8.onnx", "encoder.int8.onnx", "joiner.int8.onnx", "tokens.txt"]))
check("English was not touched", fetch_model.ready("en"), False)
check("nothing is left over from the download", sorted(p.name for p in config.MODELS_DIR.iterdir()), [fetch_model.MODELS[AR]["folder"]])
check("the status tells every page Arabic is ready", c.get("/api/status").json()["speech"]["ar"]["state"], "ready")
check("asking again downloads nothing more", (c.post("/api/speech/ar", headers=ORIGIN).status_code, len(downloads)), (200, 1))
check("English can't be removed", c.delete("/api/speech/en", headers=ORIGIN).status_code, 400)

transcribe._pool(AR).made += 1                  # pretend a video is transcribing in Arabic right now
check("a model in use is not removed", (c.delete("/api/speech/ar", headers=ORIGIN).status_code, fetch_model.ready("ar")), (409, True))
transcribe._pool(AR).made -= 1
check("Arabic can be removed when nothing uses it", (c.delete("/api/speech/ar", headers=ORIGIN).status_code, fetch_model.folder("ar").exists()), (200, False))

# ---- a model that hears many languages, and picking which model hears a language
def wait_ready(model):
    for _ in range(100):
        if fetch_model.model_ready(model):
            return True
        time.sleep(0.05)
    return False


check("Spanish needs the 25-language model", (fetch_model.model_for("es"), fetch_model.status("es")), (EU, "missing"))
check("...asked for by language, that model is downloaded", c.post("/api/speech/es", headers=ORIGIN).status_code == 200 and wait_ready(EU), True)
check("...and now Spanish, French and Russian can all be heard", [fetch_model.ready(x) for x in ("es", "fr", "ru")], [True, True, True])
check("...with one model, loaded once for all of them", transcribe._pool(fetch_model.model_for("es")) is transcribe._pool(fetch_model.model_for("fr")), True)
check("...and the add-video page offers them", c.get("/api/status").json()["speech"]["fr"]["state"], "ready")
c.post(f"/api/speech/{RU3}", headers=ORIGIN)
wait_ready(RU3)
check("a model made for Russian is used for it before the 25-language one", fetch_model.model_for("ru"), RU3)
s = c.get("/api/speech").json()
check("the page asks which model hears Russian", [(x["lang"], x["using"], sorted(x["options"])) for x in s["choices"]], [("ru", RU3, sorted([RU3, EU]))])
check("the admin can pick the other one", c.put("/api/speech/choice", json={"lang": "ru", "model": EU}, headers=ORIGIN).status_code, 200)
check("...and it is used from then on", fetch_model.model_for("ru"), EU)
check("a model that isn't downloaded can't be picked", c.put("/api/speech/choice", json={"lang": "ru", "model": RU2}, headers=ORIGIN).status_code, 400)
check("a model that doesn't hear the language can't be picked", c.put("/api/speech/choice", json={"lang": "ru", "model": AR}, headers=ORIGIN).status_code, 400)
check("another website can't change the pick", c.put("/api/speech/choice", json={"lang": "ru", "model": RU3}, headers={"Origin": "https://evil.example"}).status_code, 403)
c.delete(f"/api/speech/{EU}", headers=ORIGIN)
check("when the picked model is removed, the other one is used again", (fetch_model.model_for("ru"), fetch_model.ready("es")), (RU3, False))

# ---- choosing the language
check("a video can be marked as Arabic", jobs.clean_options({"lang": "ar"}), {"lang": "ar"})
check("an unknown language becomes English", jobs.clean_options({"lang": "xx"}), {"lang": "en"})
check("videos are English unless chosen", jobs.DEFAULTS["lang"], "en")
check("a creator can speak Arabic", creators._clean({"lang": "ar"}), {"lang": "ar"})
check("...but not a made-up language", creators._clean({"lang": "<b>"}), {"lang": "en"})
r = c.post("/api/creators", json={"name": "Arabic speaker"}, headers=ORIGIN)
cid = r.json()["id"]
c.put(f"/api/creators/{cid}", json={"lang": "ar"}, headers=ORIGIN)
from studio import auth, ctx  # noqa: E402
with ctx.as_user(auth.local_user().id):
    cr = creators.get(cid)
    check("the creator's language is kept", cr.get("lang"), "ar")
    try:
        live.start_session(cr, "https://www.twitch.tv/someone")
        said = ""
    except ValueError as e:
        said = str(e)
    check("recording an Arabic creator without the model says what to do", "Speech models" in said, True)

# ---- Arabic words
tokens = ["▁ال", "ك", "ت", "ا", "بُ", "▁جـ", "ميل", "،", "▁ok"]
words = transcribe._words(tokens, [0.0, 0.1, 0.2, 0.3, 0.4, 0.6, 0.7, 0.8, 1.0], 0, 32000)
check("Arabic pieces join into words, vowel marks and the stretching line removed, punctuation kept",
      [w["w"] for w in words], ["الكتاب", "جميل،", "ok"])
check("live word matching works in Arabic letters", (live._plain("الكتابُ"), live._plain("Clip-That!")), ("الكتاب", "clipthat"))

from studio import roman  # noqa: E402
check("Arabic without the AI is spelled in Roman letters the caption font can draw, hamza and commas too",
      roman.to_roman("قابلت نوران أنا، إن شاء الله؟"), lambda t: not roman.OTHER_SCRIPT.search(t) and "," in t and "?" in t)

# ---- the AI is told about English words in Arabic letters, only when the transcript is in Arabic letters
arabic = "[1] " + "مرحبا بكم في الحلقة الجديدة سبسكرايب " * 3
check("an Arabic transcript gets the note", brain.ARABIC_NOTE in brain._rules(15, 60, arabic), True)
check("an English one does not", brain.ARABIC_NOTE in brain._rules(15, 60, "[1] hello and welcome back " * 5), False)

# ---- the second machine: never the wrong language's model
class Reply:
    def __init__(self, code, body):
        self.status_code, self.body = code, body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)

    def json(self):
        return self.body


import httpx  # noqa: E402
real_post = httpx.post
piece = [transcribe.np.zeros(16000, dtype="float32")]
old = {"pieces": [{"tokens": ["▁hi"], "timestamps": [0.0]}]}
httpx.post = lambda *a, **k: Reply(200, old)               # an older machine: answers in English, says no language
try:
    transcribe._decode_remote(piece, "ar")
    got = "used"
except transcribe.RemoteLacks:
    got = "refused"
check("an older machine's English answer is not used for Arabic", got, "refused")
check("...but still used for English", transcribe._decode_remote(piece, "en"), [(["▁hi"], [0.0])])
httpx.post = lambda *a, **k: Reply(409, {})
try:
    transcribe._decode_remote(piece, "ar")
    got = "used"
except transcribe.RemoteLacks:
    got = "refused"
check("a machine without the Arabic model says so", got, "refused")
httpx.post = lambda *a, **k: Reply(200, dict(old, lang="ar"))
check("a machine with the Arabic model is used", transcribe._decode_remote(piece, "ar"), [(["▁hi"], [0.0])])
httpx.post = real_post

print("ALL PASSED" if not fails else f"{len(fails)} failed")
shutil.rmtree(os.environ["PEAKCUT_DATA"], ignore_errors=True)
sys.exit(1 if fails else 0)

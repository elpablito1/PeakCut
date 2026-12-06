"""Twitch chat emotes on the heading in place of plain emoji.

The AI still picks one emoji from its short list (no extra words in the prompt, so no extra tokens). When the clip is
drawn, that emoji is swapped for an emote with the same feeling that the channel's chat really uses: 💀 becomes KEKW,
💔 becomes Sadge, and so on. Emotes come from Twitch itself, BetterTTV, 7TV and FrankerFaceZ, all public lists that
need no key. A channel without a matching emote, or any list that can't be read, keeps the emoji."""
import hashlib
import json
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from . import config

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"}
TWITCH_WEB = "kimne78kx3ncx6brgo4mv6wki5h1ko"     # the public client id Twitch's own website uses (see profiles.py)
KEEP_FOR = 24 * 3600                              # a channel's list is read again once a day
DIR = config.DATA_DIR / "emotes"

# For each emoji the AI may pick: emotes with the same feeling, most loved first. The clip gets one the channel has,
# a different one from clip to clip, so the headings don't all end the same way.
LAUGH = ["KEKW", "OMEGALUL", "LULW", "ICANT", "pepeLaugh", "PepeLaugh", "KEKL", "LUL"]
SAD = ["Sadge", "PepeHands", "peepoSad", "BibleThump", "FeelsBadMan"]
HYPE = ["PogU", "POGGERS", "Pog", "PagMan", "HYPERS", "PogChamp"]
SCARED = ["monkaW", "monkaS", "WutFace", "D:", "NotLikeThis"]
CHAD = ["GIGACHAD", "Chad", "EZ", "Clap"]
MOODS = {
    "😭": ["ICANT", *LAUGH], "💀": ["ICANT", "Deadge", *LAUGH], "😂": LAUGH, "🤣": LAUGH,
    "💔": SAD, "🔥": HYPE, "🤯": ["5Head", *HYPE],
    "👀": ["Stare", "monkaHmm", "Susge", "HUH"], "😳": ["HUH", *SCARED], "😱": SCARED, "😬": ["Aware", "monkaS", "NotLikeThis", "D:"],
    "😤": ["Madge", "WeirdChamp", "DansGame", "BabyRage"], "🥶": ["EZ", *CHAD], "👑": CHAD, "🐐": CHAD, "💯": ["Clap", "EZ", "YEP", "SeemsGood"],
    "🤡": ["Clueless", "Copium", "Pepega", "4Head"], "🫡": ["o7", "peepoSalute", "Salute"], "🙏": ["Prayge", "PrayBee"],
    "😈": ["Kappa", "peepoGiggles"], "🥹": ["peepoHappy", "FeelsStrongMan", "FeelsOkayMan", "PepeHands"],
}
# A heading the AI wrote without an emoji gets one on every other clip, picked by what kind of moment it is (the AI
# already says that for every clip, so this costs nothing), and only when the channel has an emote for it.
CATEGORY = {"funny": "😂", "fail": "😭", "clutch": "🔥", "rage": "😤", "shock": "😱", "take": "👀", "story": "👀"}
_lock = threading.Lock()


def every_other(clip_id: str) -> bool:
    """Every other clip of a video or stream: clip001, clip003... (by the number in its id)."""
    n = re.sub(r"\D", "", str(clip_id))
    return (int(n) if n else int(hashlib.md5(str(clip_id).encode()).hexdigest(), 16)) % 2 == 1


def login_of(job: dict, creator: dict = None) -> str:
    """The Twitch channel a video or recording comes from ("" when it isn't Twitch)."""
    for url in ((job.get("source") or {}).get("url") or "", (creator or {}).get("channel") or ""):
        p = urlparse(url if "://" in url else "https://" + url)
        if "twitch.tv" not in (p.hostname or ""):
            continue
        first = (p.path.strip("/").split("/") or [""])[0].lower()
        if first and first not in ("videos", "clip", "clips") and re.fullmatch(r"\w{2,40}", first):
            return first
        up = str(job.get("uploader") or "").lower()     # a past broadcast (twitch.tv/videos/123): the channel's name
        if re.fullmatch(r"\w{2,40}", up):
            return up
    return ""


def _get(url, **kw):
    import httpx
    r = (httpx.post if "json" in kw else httpx.get)(url, headers={**UA, **kw.pop("headers", {})}, timeout=10, **kw)
    r.raise_for_status()
    return r.json()


def _read_all(login: str) -> dict:
    """{emote name: picture address} for this channel and the global sets. Each list is tried on its own."""
    out = {}

    def add(fn):
        try:
            for name, url in fn():
                out.setdefault(name, url)          # the channel's own first, then the global ones
        except Exception:  # noqa: BLE001 - one list down: the others still count
            pass
    q = 'query($l:String!){user(login:$l){id}}'
    uid = ""
    try:
        uid = ((_get("https://gql.twitch.tv/gql", json={"query": q, "variables": {"l": login}},
                     headers={"Client-ID": TWITCH_WEB}).get("data") or {}).get("user") or {}).get("id") or ""
    except Exception:  # noqa: BLE001
        pass
    if uid:
        add(lambda: [(e["name"], f"https:{e['data']['host']['url']}/4x.webp")
                     for e in (_get(f"https://7tv.io/v3/users/twitch/{uid}").get("emote_set") or {}).get("emotes") or []])
        add(lambda: [(e["code"], f"https://cdn.betterttv.net/emote/{e['id']}/3x")
                     for j in [_get(f"https://api.betterttv.net/3/cached/users/twitch/{uid}")]
                     for e in j.get("channelEmotes", []) + j.get("sharedEmotes", [])])
        add(lambda: [(e["name"], e["urls"].get("4") or e["urls"].get("2") or e["urls"]["1"])
                     for s in _get(f"https://api.frankerfacez.com/v1/room/id/{uid}")["sets"].values() for e in s["emoticons"]])
    add(lambda: [(e["name"], f"https:{e['data']['host']['url']}/4x.webp") for e in _get("https://7tv.io/v3/emote-sets/global")["emotes"]])
    add(lambda: [(e["code"], f"https://cdn.betterttv.net/emote/{e['id']}/3x") for e in _get("https://api.betterttv.net/3/cached/emotes/global")])
    add(lambda: [(e["name"], e["urls"].get("4") or e["urls"].get("2") or e["urls"]["1"])
                 for s in _get("https://api.frankerfacez.com/v1/set/global")["sets"].values() for e in s["emoticons"]])
    add(lambda: [(e["token"], f"https://static-cdn.jtvnw.net/emoticons/v2/{e['id']}/static/dark/3.0")
                 for e in ((_get("https://gql.twitch.tv/gql", json={"query": '{emoteSet(id:"0"){emotes{id token}}}'},
                                 headers={"Client-ID": TWITCH_WEB}).get("data") or {}).get("emoteSet") or {}).get("emotes") or []])
    return {k: v for k, v in out.items() if isinstance(v, str) and v.startswith("https://")}


def channel(login: str) -> dict:
    """The channel's emotes, kept on disk for a day ({} when none could be read)."""
    if not re.fullmatch(r"\w{2,40}", login or ""):
        return {}
    f = DIR / f"{login}.json"
    with _lock:
        try:
            if time.time() - f.stat().st_mtime < KEEP_FOR:
                return json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        found = _read_all(login)
        if found:
            DIR.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(found), encoding="utf-8")
        return found


def pick(ch: str, have: dict, seed: str = ""):
    """(name, address) of an emote for this emoji that the channel has, or None. The seed (the clip) picks among them."""
    names = [n for n in dict.fromkeys(MOODS.get(ch, [])) if n in have]
    if not names:
        return None
    n = names[int(hashlib.md5(seed.encode()).hexdigest(), 16) % min(3, len(names))]   # among the three best loved
    return n, have[n]


def picture(url: str) -> Path:
    """The emote's picture on disk, downloaded once: a moving emote keeps every frame (an animated PNG, which ffmpeg
    can loop with its see-through parts). None when it can't be had."""
    f = DIR / "img" / (hashlib.md5(url.encode()).hexdigest() + "-a.png")
    if f.is_file():
        return f
    try:
        import io
        import httpx
        from PIL import Image, ImageSequence
        r = httpx.get(url, headers=UA, timeout=15, follow_redirects=True)
        r.raise_for_status()
        if len(r.content) > 5_000_000:
            return None
        im = Image.open(io.BytesIO(r.content))
        frames, times = [], []
        for fr in ImageSequence.Iterator(im):
            times.append(max(20, int(fr.info.get("duration") or 50)))
            frames.append(fr.convert("RGBA"))
            if len(frames) >= 200:                  # about ten seconds of animation is plenty for a loop
                break
        f.parent.mkdir(parents=True, exist_ok=True)
        if len(frames) > 1:
            frames[0].save(f, save_all=True, append_images=frames[1:], duration=times, loop=0)
        else:
            frames[0].save(f)
        return f
    except Exception:  # noqa: BLE001 - the emoji is drawn instead
        return None


def for_clip(hook_emoji: list, login: str, seed: str) -> dict:
    """{emoji: emote picture} for the emoji on one heading."""
    if not login or not hook_emoji:
        return {}
    have, out = channel(login), {}
    for ch in hook_emoji:
        got = pick(ch, have, seed)
        p = picture(got[1]) if got else None
        if p:
            out[ch] = p
    return out

"""Twitch emotes in place of the heading's emoji: the right channel is found, an emote with the same feeling is picked,
it changes from clip to clip, and anything else keeps its emoji. The network is replaced: nothing leaves this machine."""
import os
import sys
import tempfile
from pathlib import Path

os.environ["PEAKCUT_DATA"] = tempfile.mkdtemp(prefix="pc-emotes-")
sys.path.insert(0, ".")
from studio import emotes, render  # noqa: E402

fails = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  {extra}" if extra and not ok else ""))
    ok or fails.append(name)


check("a channel link gives its name", emotes.login_of({"source": {"url": "https://www.twitch.tv/Not_Viiroz"}}) == "not_viiroz")
check("a past broadcast gives the channel's name",
      emotes.login_of({"source": {"url": "https://www.twitch.tv/videos/123"}, "uploader": "xQc"}) == "xqc")
check("a creator's Twitch channel counts", emotes.login_of({"source": {"url": "https://youtu.be/x"}}, {"channel": "twitch.tv/abc"}) == "abc")
check("YouTube is not Twitch", emotes.login_of({"source": {"url": "https://youtube.com/watch?v=x"}, "uploader": "Kai"}) == "")

have = {"KEKW": "https://e/kekw", "OMEGALUL": "https://e/omega", "LULW": "https://e/lulw", "Sadge": "https://e/sadge"}
check("a laughing emoji becomes a laughing emote", emotes.pick("💀", have, "a")[0] in ("KEKW", "OMEGALUL", "LULW"))
check("a sad one becomes Sadge", emotes.pick("💔", have, "a")[0] == "Sadge")
check("no emote with that feeling: none", emotes.pick("🙏", have, "a") is None)
check("different clips get different emotes", len({emotes.pick("😂", have, f"clip{i}")[0] for i in range(30)}) > 1)

pic = Path(os.environ["PEAKCUT_DATA"]) / "e.png"
from PIL import Image  # noqa: E402
Image.new("RGBA", (112, 56), (255, 0, 0, 255)).save(pic)              # a wide emote
emotes.channel = lambda login: have if login == "chan" else {}
emotes.picture = lambda url: pic
check("the clip's emoji is swapped for the picture", emotes.for_clip(["💔"], "chan", "x") == {"💔": pic})
check("not Twitch: nothing swapped", emotes.for_clip(["💔"], "", "x") == {})
out = Path(os.environ["PEAKCUT_DATA"]) / "out.png"
check("the emote is drawn in the emoji's square, not stretched",
      render.emoji_png("💔", out, 60, pic) and Image.open(out).size == (60, 60) and Image.open(out).getpixel((30, 5))[3] == 0)

moving = Path(os.environ["PEAKCUT_DATA"]) / "m.png"
Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(moving, save_all=True, duration=[80, 80],
                                                   append_images=[Image.new("RGBA", (64, 64), (0, 0, 255, 255))], loop=0)
out2 = Path(os.environ["PEAKCUT_DATA"]) / "out2.png"
check("a moving emote keeps its frames", render.emoji_png("😂", out2, 60, moving) and Image.open(out2).n_frames == 2)

check("every other clip: clip001 and clip003, not clip002",
      [emotes.every_other(f"clip00{i}") for i in (1, 2, 3)] == [True, False, True])
check("a heading without an emoji gets one by the kind of moment",
      emotes.CATEGORY["funny"] == "😂" and emotes.pick(emotes.CATEGORY["funny"], have, "clip001")[0] in ("KEKW", "OMEGALUL", "LULW"))
from studio import creators  # noqa: E402
check("the switch is on for every streamer unless turned off", creators.DEFAULTS["twitch_emotes"] is True)

print("ALL PASSED" if not fails else f"{len(fails)} failed")
sys.exit(1 if fails else 0)

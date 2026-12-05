"""A pasted link that is a live stream starts live clipping (pull request #83 of the original PeakCut): the streamer
is found or made, the video's options become theirs, the spoken language too, and the recording starts.
The recording itself is replaced: nothing is downloaded."""
import os
import sys
import tempfile

os.environ["PEAKCUT_DATA"] = tempfile.mkdtemp(prefix="pc-livelink-")
sys.path.insert(0, ".")
from studio import auth, creators, ctx, db, jobs, live  # noqa: E402

db.init()
fails = []


def check(name, ok, extra=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  {extra}" if extra and not ok else ""))
    ok or fails.append(name)


started, running = [], set()
live.start_session = lambda c, url=None: started.append((c["id"], url)) or {}
live.active_for = lambda cid: cid in running
URL, META = "https://www.twitch.tv/somestreamer", {"uploader": "SomeStreamer", "title": "Ranked all day"}

with ctx.as_user(auth.local_user().id):
    job = {"user": ctx.uid(), "creator": None, "options": {"min_len": 20, "max_len": 45, "lang": "ru", "captions": True, "hook_text": ""}}
    cid = jobs._start_live_from_link(job, URL, META)
    c = creators.get(cid)
    check("a new streamer is made, named after the channel", c and c["name"] == "SomeStreamer")
    check("the video's options become theirs, the spoken language too",
          c["min_len"] == 20 and c["max_len"] == 45 and c["lang"] == "ru", str({k: c.get(k) for k in ("min_len", "max_len", "lang")}))
    check("the recording is started on the pasted link", started == [(cid, URL)], str(started))
    job2 = {"user": ctx.uid(), "creator": None, "options": {"min_len": 30, "lang": "en"}}
    check("the same channel again: the same streamer, not a second one", jobs._start_live_from_link(job2, URL, META) == cid
          and len([x for x in creators.all_creators() if x["name"] == "SomeStreamer"]) == 1)
    check("and their settings follow the new choice", creators.get(cid)["lang"] == "en" and creators.get(cid)["min_len"] == 30)
    running.add(cid)
    try:
        jobs._start_live_from_link(job2, URL, META)
        said = ""
    except RuntimeError as e:
        said = str(e)
    check("already being recorded: says so instead of starting twice", "already being recorded" in said and len(started) == 2, said)

print("ALL PASSED" if not fails else f"{len(fails)} failed")
db.engine.dispose()
sys.exit(1 if fails else 0)

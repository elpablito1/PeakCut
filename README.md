# PeakCut: multilingual and optimized

Turn long videos and live streams into captioned vertical clips, ready to post. Free and open source: run it on
your own computer or server, with your own AI key.

This is a fork of [haziqahmedqasmi/PeakCut](https://github.com/haziqahmedqasmi/PeakCut) that understands speech in
26 languages and does the same work faster and with fewer AI tokens. Everything else works as in the original.

### What this fork adds

- **26 spoken languages.** Settings → Speech models downloads a speech model when a language needs it: GigaAM for
  Russian, Parakeet for 25 European languages (Spanish, French, German, Italian, Polish, Ukrainian and more), a
  Portuguese model, Arabic as before, and a small, fast English model for slow computers. When two models hear the
  same language, you pick which one is used.
- **Captions in the right letters.** Russian, Ukrainian and Bulgarian stay in Cyrillic, Russian can be chosen as
  the caption language, and captions fall back to a font that has every letter, so none shows up as a box.
- **Twitch emotes on the big text.** On clips from Twitch, the heading's emoji becomes the channel's own emote with
  the same feeling (💀 becomes KEKW, 💔 Sadge), from Twitch, BetterTTV, 7TV and FrankerFaceZ; moving emotes move.
  No extra AI tokens.
- **The dashboard in Russian.** Settings → Language switches the pages between English and Russian (it starts in
  Russian when the browser is set to Russian).
- **Fewer AI tokens.** When a downloaded model already hears a clip's language, the sound is no longer sent to the
  AI a second time just for word timings.
- **Speech to text on an NVIDIA graphics card** on your own computer, through Docker: about 3 times faster than the
  processor (10 minutes of English in 6.6 seconds on an RTX 5070 Ti) and a little more accurate.
  See [Faster speech to text](#faster-speech-to-text-with-an-nvidia-graphics-card).
- **Still-screen check about 7 times faster.** Game menus, loading and "be right back" screens are found on
  smaller frames; clips are still cut from the original in full quality.
- **Easier to install.** A step-by-step Quick start with a Python virtual environment or Docker on your own
  computer, a fix for fresh installs that answered every request with an error, and update notices that follow
  this fork.

The hosted version at [peakcut.haziqqasmi.com](https://peakcut.haziqqasmi.com) runs the original PeakCut, without
these changes.

Paste a YouTube, Twitch or Kick link (or upload a file) and PeakCut finds the moments worth clipping, cuts them to
9:16, adds word-by-word captions and a hook, and can post them to your connected accounts. It can also record a
creator's live stream and clip the highlights while the stream is still running.

## What it does

- **Clips from any video.** Transcribes the audio, asks an AI which moments would hold a stranger's attention, and
  renders each one with captions in one of three styles.
- **Live clipping.** Records a stream into a rolling buffer and clips as it happens, using loudness, chat activity
  and the transcript.
- **Workspaces per creator.** Channels, clip settings, posting rules and an activity log for each creator you clip.
- **Posting.** Connect YouTube, Instagram and TikTok in one click, then queue or auto-post finished clips, with
  spacing and daily caps (see [DEPLOY.md](DEPLOY.md#connecting-youtube-instagram-and-tiktok) for the one-time setup).
- **No sign-in on your own computer.** It opens straight into the dashboard. On a shared server, switch accounts on
  (`PEAKCUT_ACCOUNTS=1`) for email or Google sign-in and an admin dashboard.
- **Your own AI.** Gemini, OpenAI, Grok, Groq, OpenRouter, Claude, a local model through Ollama, or anything that
  speaks the OpenAI chat format. A working AI key is needed: without one, no clips are made.

## Quick start

There are two ways to run PeakCut on your own computer. Both give the same app at http://127.0.0.1:8765.

| | Python | Docker |
|---|---|---|
| Good for | Everyday use, the app icon, automatic updates | Trying it out without installing Python or ffmpeg |
| You install | [Python 3.11+](https://www.python.org/downloads/) (3.10 works), `ffmpeg`, `git` | [Docker Desktop](https://www.docker.com/products/docker-desktop/), `git` |
| Speed | Uses every core directly | A little slower on Windows and Mac |

Either way you also need a key for an AI service (see [Choose your AI](#choose-your-ai)); Gemini has a free plan.

### 1. Pick a folder

Put PeakCut in a short folder that stays put: `C:\peakcut` on Windows, `~/peakcut` on a Mac or Linux. Not inside a
temporary folder or an AI assistant's workspace: those get cleaned up, and on Windows a folder that deep stops the
speech model from loading (Windows can't open files whose full path is over 260 characters). If an AI assistant
installs it for you, it should ask you where to put it first ([AGENTS.md](AGENTS.md) tells it to).

### 2a. Run with Python

Install `ffmpeg` first. Windows: `winget install Gyan.FFmpeg`. Mac: `brew install ffmpeg`. Linux:
`sudo apt install ffmpeg python3-venv`. PeakCut finds `ffmpeg` by itself and says so in the dashboard if it is missing.

PeakCut gets its own virtual environment (a `.venv` folder inside PeakCut), so its libraries never mix with
other Python programs on your computer. There is no need to "activate" it: the commands below call its Python
directly.

**Windows** (PowerShell):

```powershell
git clone https://github.com/elpablito1/PeakCut.git C:\peakcut
cd C:\peakcut
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m studio.server
```

**Mac or Linux:**

```bash
git clone https://github.com/elpablito1/PeakCut.git ~/peakcut
cd ~/peakcut
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio.server
```

Next time, only the last two lines are needed: go to the folder and start the server. Stop it with `Ctrl+C`.
**Settings → App** can also add a PeakCut icon that starts it and opens it in its own window.

### 2b. Or run with Docker

Start Docker Desktop, then:

```bash
git clone https://github.com/elpablito1/PeakCut.git ~/peakcut
cd ~/peakcut
docker compose -f docker-compose.local.yml up -d --build
```

On Windows, clone into `C:\peakcut` instead. The first build takes a few minutes. This runs one container with
no sign-in, reachable from this computer only. Your videos, clips, settings and speech models are kept in the `data`
folder inside PeakCut, so they survive rebuilds. An optional `.env` file (copy [`.env.example`](.env.example)) is
read too.

| To... | Run, in the PeakCut folder |
|---|---|
| See what it is doing | `docker compose -f docker-compose.local.yml logs -f` |
| Stop it | `docker compose -f docker-compose.local.yml down` |
| Start it again | `docker compose -f docker-compose.local.yml up -d` |

It starts again by itself when Docker Desktop starts, until you stop it. For a server other people can reach, use
`docker-compose.yml` instead: see [Deploy](#deploy).

### 3. First steps

1. Open http://127.0.0.1:8765. There is no sign-in: it opens straight into the dashboard.
2. The first start downloads the English speech model by itself (about 480 MB, once). Videos wait until it is here.
3. Open the **AI** page (the AI card at the bottom of the sidebar), choose your AI service, paste your key and press
   **Save and test**.
4. Paste a video link on the home page and press **Make clips**.
5. For videos in other languages, download their speech model in **Settings → Speech models**
   (see [Videos in other languages](#videos-in-other-languages)).

## Choose your AI

PeakCut needs a chat model that can return JSON. The easy way is in the dashboard: the **AI** page. Pick the
service, paste your key, press **Find models** to choose from the service's own list, then **Save and test**. The
key is kept in the data folder on your machine and is never shown again.

If you prefer a file (or run a server), the same three things can go in `.env`. What is saved in the dashboard wins:

```ini
PEAKCUT_AI_PROVIDER=gemini
PEAKCUT_AI_MODELS=gemini-3.5-flash-lite,gemini-3.1-flash-lite
PEAKCUT_AI_KEY=your-key-here
```

**Which Gemini model.** Older models may be refused for new keys: in Settings, AI, press **Find models** to see what
yours can use.

| `PEAKCUT_AI_PROVIDER` | Service | Where to get a key |
|---|---|---|
| `gemini` | Google Gemini | https://aistudio.google.com/apikey |
| `openai` | OpenAI | https://platform.openai.com/api-keys |
| `xai` | Grok (xAI) | https://console.x.ai |
| `groq` | Groq | https://console.groq.com/keys |
| `openrouter` | OpenRouter (many models, one key) | https://openrouter.ai/keys |
| `anthropic` | Claude | https://console.anthropic.com |
| `deepseek` | DeepSeek | https://platform.deepseek.com/api_keys |
| `mistral` | Mistral | https://console.mistral.ai/api-keys |
| `together`, `fireworks`, `cerebras`, `nvidia` | Hosted open models | each service's own site |
| `moonshot`, `qwen` | Kimi, Qwen | each service's own site |
| `lmstudio` | A model on your own machine, no key | https://lmstudio.ai |
| `ollama` | A model on your own machine, no key | https://ollama.com |
| `custom` | Any OpenAI-compatible address: also set `PEAKCUT_AI_BASE_URL` | |

- `PEAKCUT_AI_MODELS` is the model id exactly as the service names it. Model names change often, so check the
  service's current list. Several ids separated by commas are tried in order, which gives you a fallback.
- A fast, inexpensive model is the right choice. A one-hour video is read in about four requests.
- You pay the AI service directly for what you use. The **AI usage** page in the app shows how many requests and
  tokens each video took.
- Speech to text does not use the AI service. It runs on your own machine, so audio never leaves it.

### Videos in Arabic

PeakCut hears English by default. To clip videos in Arabic, add the Arabic speech model once in
**Settings → Speech models** (about 107 MB), or choose **Arabic** under Options when adding a video and PeakCut
offers to download it. Set a creator's language on their Setup page so their live recordings use it too.
It understands Modern Standard Arabic and everyday dialects, and the AI turns English words said in between
back into English. Captions on the clips are in English.

### Videos in other languages

**Settings → Speech models** lists every speech model PeakCut can download, with its size and the languages it
hears: GigaAM for Russian, a Portuguese model, Parakeet for 25 European languages (Spanish, French, German,
Italian, Polish, Ukrainian and more) and a smaller, faster English model for slow computers. Download one, or just
choose the language under Options when adding a video and PeakCut offers to download what it needs. When two
downloaded models hear the same language, pick which one is used on the same page.

Captions keep the language spoken when it is written in Latin letters, and Russian, Ukrainian and Bulgarian stay in
Cyrillic letters. Russian can also be picked as the caption language for videos in other languages.

### Faster speech to text with an NVIDIA graphics card

On a computer with an NVIDIA card, a small helper in Docker can turn speech into text on the card: English is
about three times faster than on the processor (10 minutes of speech in about 7 seconds on an RTX 5070 Ti) and a
little more accurate, because the card runs the full model instead of the compact one. It needs Docker Desktop (on
Windows with WSL 2, which passes the card through) and a recent NVIDIA driver. The first start downloads the model
(about 1.1 GB). Pick any long random text as the shared secret:

```
PEAKCUT_ASR_TOKEN=<secret> PEAKCUT_ASR_BIND=127.0.0.1 docker compose -f deploy/gpu/docker-compose.yml up -d --build
```

In Windows PowerShell:

```powershell
$env:PEAKCUT_ASR_TOKEN="<secret>"; $env:PEAKCUT_ASR_BIND="127.0.0.1"; docker compose -f deploy/gpu/docker-compose.yml up -d --build
```

Then add to PeakCut's `.env` and restart it:

```
PEAKCUT_ASR_URL=http://127.0.0.1:9000
PEAKCUT_ASR_TOKEN=<the same secret>
```

If PeakCut itself runs in Docker (`docker-compose.local.yml`), use `http://host.docker.internal:9000` instead. Other
languages are still done on the processor; when the helper is stopped, PeakCut quietly does everything on the
processor again. (Running the card's speech library directly on Windows, without Docker, crashes on current
cards, which is why this goes through Docker.)

## Settings

Everything is set through environment variables, normally in a `.env` file next to this README.
[`.env.example`](.env.example) lists every setting with a short explanation. The ones that matter first:

| Setting | What it is for |
|---|---|
| `PEAKCUT_AI_PROVIDER`, `PEAKCUT_AI_MODELS`, `PEAKCUT_AI_KEY` | The AI that picks clips and writes titles (or set it in the dashboard) |
| `PEAKCUT_ACCOUNTS` | `1` makes everyone sign in. Use it on any server other people can reach |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Optional: Sign in with Google, and connecting YouTube |
| `PEAKCUT_SMTP_*`, `PEAKCUT_MAIL_FROM` | Optional: confirmation and password emails |
| `PEAKCUT_DATA` | Where videos, clips and the database are kept (default `./data`) |

`.env`, the `secrets/` folder and all user data are ignored by git. Keep keys there, never in the code.

## Admins

This only matters with accounts switched on (`PEAKCUT_ACCOUNTS=1`); without them you are the owner and can do
everything. An account is an admin only when the database says so. No email address is special in the code and no web request
can change a role. Do it on the machine that runs PeakCut:

```bash
.venv/bin/python -m studio.admin grant you@example.com
```

(With Docker on a server: `docker compose exec app python -m studio.admin grant you@example.com`.)

`revoke` and `list` work the same way. The admin dashboard is at `/admin` and answers "not found" to everyone else.

## How it is built

| Part | What it is |
|---|---|
| `studio/` | The server: FastAPI, the clip pipeline, live recording, accounts |
| `studio/ai.py` | The only file that talks to an AI service. Add a provider here |
| `web/` | The pages: landing, sign-in, the app, the admin dashboard (plain HTML, CSS and JavaScript, no build step) |
| `tests/` | Tests that run against a throwaway copy of the app |
| `Dockerfile`, `docker-compose.local.yml` | PeakCut in Docker on your own computer |
| `deploy/`, `docker-compose.yml` | One-server deployment with PostgreSQL and automatic HTTPS |

Video work is done with `ffmpeg` and `yt-dlp`. Speech is transcribed with `sherpa-onnx` and NVIDIA's Parakeet
model (English) and FastConformer Arabic model, both released by NVIDIA under the Creative Commons Attribution 4.0
licence (CC-BY-4.0). The Arabic model was converted for sherpa-onnx with `tools/export_arabic_model.py`.
The other models (GigaAM v2 and v3 by SberDevices, MIT licence; Parakeet TDT 0.6b v3, Parakeet TDT 110m and
FastConformer Portuguese by NVIDIA, CC-BY-4.0) are the ones converted by the sherpa-onnx project. Russian captions
are drawn with Noto Sans (SIL Open Font License).
Data is kept per user: accounts in the database (SQLite on your own computer, PostgreSQL on a server), videos and
clips in each user's own folder. [AGENTS.md](AGENTS.md) is a short map of the code for contributors and AI coding
assistants.

## Where your videos and clips are kept

Everything PeakCut keeps is in one folder: videos, clips, recordings, creators, settings and the speech model. By
default it is the `data` folder inside PeakCut. **Settings, Storage** shows the folder and how much room its drive
has, opens it in one click, and lets you move it to another drive: choose the new folder, and PeakCut moves
everything there the next time it starts. If the drive is nearly full, PeakCut says so and stops taking new videos
until there is room. (`PEAKCUT_DATA` in `.env` still works and takes priority.)

## Updating

With a git install, press **Update now** on the notice in the dashboard, or switch on **Settings, Updates, Update
automatically** (off by default). It waits until nothing is recording or being made, and keeps the old version if the
new one can't start. To do it by hand instead:

PeakCut checks this fork on GitHub (`elpablito1/PeakCut`) once a minute while it runs. When a newer version is out,
the dashboard shows a notice within a minute or two (no restart needed), with what changed and how to update: ask
your AI coding assistant to do it (the notice has a sentence to paste), or stop PeakCut and run, in its folder:

| Installed with | Update by hand |
|---|---|
| Python, Windows | `git pull` then `.venv\Scripts\python -m pip install -r requirements.txt`, then start it again |
| Python, Mac or Linux | `git pull` then `.venv/bin/python -m pip install -r requirements.txt`, then start it again |
| Docker on your computer | `git pull` then `docker compose -f docker-compose.local.yml up -d --build` |
| Docker on a server | `git pull` then `docker compose up -d --build` |

Your `.env`, keys and clips are not touched. Only the two commit ids are sent to GitHub; set
`PEAKCUT_UPDATE_CHECK=0` to turn the check off, or `PEAKCUT_UPDATE_REPO=owner/name` to follow another copy.

## Deploy

To run PeakCut on a server for other people, [DEPLOY.md](DEPLOY.md) walks through a single server with Docker: the
app, PostgreSQL, sign-in switched on, and Caddy for HTTPS. (For your own computer, see
[Run with Docker](#2b-or-run-with-docker) instead.)

```bash
docker compose up -d --build
```

## How it behaves under load

- The page asks the server one small question every few seconds. When nothing has changed, the answer comes
  straight from memory.
- Each person's videos wait in their own line and the lines take turns, so one person cannot hold everyone up.
- The server measures its own processor, memory and disk every second. Extra videos and recordings start only
  while there is room, wait briefly when it is nearly full, and continue the moment it frees up.
- There are no limits on upload size, video length, recordings, creators or storage unless you set them in
  `.env`. Five videos can be sent at once. Request sizes are always capped, so junk can't fill the memory.

## Tests

```bash
.venv/bin/python tests/run.py
```

(On Windows: `.venv\Scripts\python tests/run.py`.)

This starts a copy of the app on a spare port with an empty temporary data folder, runs the permission, abuse and
queue tests against it, then removes it. It needs no keys and never touches real data.

## Security

- With sign-in off, PeakCut listens on this computer only (`127.0.0.1`), refuses changes sent by other websites,
  and only answers to its own address. Do not expose it to the internet that way: turn accounts on.
- Passwords are stored only as salted scrypt hashes. Sessions are random tokens stored hashed; cookies are HTTP-only.
- Every route works out who is asking from the session, never from the request, so users only reach their own data.
- Only known video sites are fetched, and text from videos is treated as data when it is shown to the AI.
- Found a problem? Please report it privately through the repository's security advisories instead of opening a
  public issue.

## Using it responsibly

Clip videos you made, or have permission to use. You are responsible for the rights to what you download, clip and
post, and for following the terms of the sites you fetch from and post to.

## Licence

[MIT](LICENSE). Caption fonts in `studio/fonts/` (Anton, Archivo Black, Poppins) are under the SIL Open Font
License; the licence texts are in the same folder.

The licence covers the code, not the PeakCut name or logo: see [TRADEMARKS.md](TRADEMARKS.md).

# ============================================================
#   UNIVERSE.PY — SteelStorm Wrestling: an original, fictional
#   AI wrestling universe (our own characters, our own canon).
#   Images come from the free Pollinations.ai generator and are
#   turned into cinematic motion clips. No real people, no real
#   promotions — 100% original IP for this channel.
# ============================================================

import json
import os
import random
import urllib.parse

PROMOTION = "SteelStorm Wrestling"
WEEKLY_SHOW = "SteelStorm Saturday Night"

STATE_DIR = os.environ.get("YT_BOT_DATA_DIR") or os.path.expanduser("~/youtube_bot_data")
STATE_FILE = os.path.join(STATE_DIR, "universe.json")

# The roster: every wrestler has a FIXED look that goes into every image
# prompt, so the same character stays recognizable across videos.
ROSTER = [
    {"name": "Rex Tempest", "role": "World Champion, dominant powerhouse",
     "look": "huge muscular male wrestler, short black beard, crimson and gold armored wrestling gear, gold world championship belt"},
    {"name": "Kade Vortex", "role": "fearless high-flyer chasing the title",
     "look": "lean athletic male wrestler, electric blue mohawk, silver and blue wrestling tights, lightning bolt face paint"},
    {"name": "The Mirage", "role": "mysterious masked trickster",
     "look": "male wrestler in full purple and teal lucha mask with mirror shards pattern, black sleeveless bodysuit"},
    {"name": "Darius Kane", "role": "ruthless veteran heel",
     "look": "tall grizzled male wrestler, grey streaked hair, long black leather coat over dark green wrestling gear"},
    {"name": "Luna Strike", "role": "Women's Champion, striking specialist",
     "look": "athletic female wrestler, platinum blonde braid, white and gold wrestling gear, silver women's championship belt"},
    {"name": "Scarlett Vale", "role": "cunning women's division heel",
     "look": "female wrestler, long dark red hair, scarlet and black wrestling gear with spike shoulder pads"},
    {"name": "Goliath Mbeki", "role": "unstoppable giant",
     "look": "seven foot tall massive male wrestler, shaved head, earth tone tribal pattern wrestling gear"},
    {"name": "Jett Santana", "role": "charismatic fan favorite showman",
     "look": "male wrestler, slicked dark hair and sunglasses, orange and white flame pattern wrestling jacket and tights"},
]

DEFAULT_STATE = {
    "episode": 0,
    "champions": {"World": "Rex Tempest", "Women's": "Luna Strike"},
    "feuds": [
        {"a": "Rex Tempest", "b": "Kade Vortex", "heat": "Kade wants the World Title Rex has held for a year"},
        {"a": "The Mirage", "b": "Darius Kane", "heat": "Darius tried to unmask The Mirage on live TV"},
        {"a": "Luna Strike", "b": "Scarlett Vale", "heat": "Scarlett cost Luna a title defense and claims she is the real champion"},
        {"a": "Goliath Mbeki", "b": "Jett Santana", "heat": "David vs Goliath: Jett refuses to back down from the giant"},
    ],
    "history": [],
}

STYLE_PREFIX = ("cinematic professional wrestling photograph, fictional original wrestlers, "
                "packed arena at night, dramatic spotlights and pyro sparks")
STYLE_SUFFIX = "hyper detailed, dynamic action, broadcast camera angle, photorealistic"


def _load() -> dict:
    try:
        with open(STATE_FILE) as f:
            state = json.load(f)
        for k, v in DEFAULT_STATE.items():
            state.setdefault(k, v)
        return state
    except Exception:
        return json.loads(json.dumps(DEFAULT_STATE))


def _save(state: dict):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(state, f, indent=1)
    os.replace(tmp, STATE_FILE)


def roster_sheet() -> str:
    return "\n".join(f"- {w['name']}: {w['role']}" for w in ROSTER)


def next_episode_brief() -> dict:
    """Topic + canon block for the next fictional episode (nothing is saved yet;
    record_episode() saves after the video is really uploaded)."""
    state = _load()
    episode = state.get("episode", 0) + 1
    feud = state["feuds"][(episode - 1) % len(state["feuds"])]
    topic = f"{PROMOTION} Episode {episode}: {feud['a']} vs {feud['b']}"
    history = "\n".join(f"- {h}" for h in state.get("history", [])[-4:]) or "- This is early in the season."
    champions = ", ".join(f"{t} Champion: {n}" for t, n in state.get("champions", {}).items())

    prompt_block = f"""THE UNIVERSE (our original fiction - treat it as completely real inside the video):
Promotion: {PROMOTION}. Weekly show: {WEEKLY_SHOW}.
{champions}.
Roster:
{roster_sheet()}
TONIGHT'S MAIN EVENT: {feud['a']} vs {feud['b']} - {feud['heat']}.
Recent episodes:
{history}
BOOKING RULES: call the match beat by beat with a clear finish (clean win, DQ, or screwy finish),
but championships DO NOT change hands tonight. Continue the feud's story and end on a hook for the next episode."""

    return {"topic": topic, "episode": episode, "feud": feud, "prompt_block": prompt_block}


def record_episode(episode: int, title: str, payoff: str = ""):
    """Save the episode into the canon once its video is uploaded."""
    state = _load()
    state["episode"] = max(state.get("episode", 0), int(episode))
    line = f"Episode {episode}: {title}" + (f" - {payoff}" if payoff else "")
    state.setdefault("history", []).append(line[:220])
    state["history"] = state["history"][-20:]
    _save(state)
    print(f"🌌 Universe: recorded {line[:80]}")


def _character_details(prompt: str) -> str:
    """Append each named character's fixed look, so they stay consistent across videos."""
    details = [w["look"] for w in ROSTER if w["name"].lower() in prompt.lower()]
    return ("; ".join(details)) if details else ""


def make_ai_portrait(name: str, out_dir: str) -> str | None:
    """Thumbnail face for a FICTIONAL roster wrestler (Pollinations, free).
    Returns a jpg path or None. Refuses names that are not on our roster."""
    w = next((r for r in ROSTER if r["name"].lower() == str(name or "").strip().lower()), None)
    if not w:
        return None
    try:
        import requests
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, f"portrait_{w['name'].replace(' ', '_').lower()}.jpg")
        if os.path.exists(path) and os.path.getsize(path) > 20000:
            return path
        prompt = (f"dramatic waist-up portrait of a fictional original pro wrestler, {w['look']}, "
                  "intense stare at camera, arena spotlights behind, dark background, "
                  "photorealistic, sharp focus, sports poster style")
        url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt)
               + f"?width=1024&height=1024&nologo=true&seed={random.randint(1, 999999)}")
        r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        if len(r.content) < 20000:
            return None
        with open(path, "wb") as f:
            f.write(r.content)
        try:  # trim the free-tier watermark strip
            from PIL import Image as _PILImage
            im = _PILImage.open(path).convert("RGB")
            im.crop((0, 0, im.width, int(im.height * 0.94))).save(path, quality=92)
        except Exception:
            pass
        print(f"🌌 AI portrait: {w['name']}")
        return path
    except Exception as e:
        print(f"⚠️  AI portrait failed ({e})")
        return None


def make_ai_clip(prompt: str, out_dir: str, idx, duration: float = 8.0) -> str | None:
    """Free jugaad: Pollinations.ai image -> cinematic zoom motion clip (mp4).

    Returns the mp4 path, or None so the caller falls back to stock footage.
    """
    try:
        import requests

        os.makedirs(out_dir, exist_ok=True)
        img_path = os.path.join(out_dir, f"ai_{idx}.jpg")
        clip_path = os.path.join(out_dir, f"ai_{idx}.mp4")

        details = _character_details(prompt)
        full = f"{STYLE_PREFIX}, {prompt}"
        if details:
            full += f", ({details})"
        full += f", {STYLE_SUFFIX}"

        url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(full[:900])
               + f"?width=1920&height=1080&nologo=true&seed={random.randint(1, 999999)}")
        r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        if len(r.content) < 20000:
            raise RuntimeError("image too small")
        with open(img_path, "wb") as f:
            f.write(r.content)

        # Trim the bottom strip (free-tier watermark), keep 16:9, refill the frame
        try:
            from PIL import Image as _PILImage
            im = _PILImage.open(img_path).convert("RGB")
            w_, h_ = im.size
            nh = int(h_ * 0.94)
            nw = int(nh * 16 / 9)
            left = max(0, (w_ - nw) // 2)
            im = im.crop((left, 0, min(w_, left + nw), nh)).resize((1920, 1080))
            im.save(img_path, quality=92)
        except Exception:
            pass

        from moviepy.editor import ImageClip
        clip = ImageClip(img_path).set_duration(duration)
        # Slow push-in: a still becomes a living broadcast shot
        clip = clip.resize(lambda t: 1.0 + 0.06 * t / duration)
        clip = clip.crop(x_center=clip.w / 2, y_center=clip.h / 2, width=1920, height=1080)
        clip.write_videofile(clip_path, fps=24, codec="libx264", preset="fast",
                             audio=False, logger=None)
        clip.close()
        if os.path.exists(clip_path) and os.path.getsize(clip_path) > 50000:
            print(f"🌌 AI scene: {os.path.basename(clip_path)} <- {prompt[:60]}")
            return clip_path
        raise RuntimeError("clip came out too small")
    except Exception as e:
        print(f"⚠️  AI scene failed ({e}); falling back to stock")
        return None

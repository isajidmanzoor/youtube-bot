# ============================================================
#   RING_SHOTS.PY - AI "WWE-style" arena ring action shots (free)
#   The legal alternative to real WWE highlight footage: Pollinations
#   images of ORIGINAL, unnamed wrestlers in a big-arena ring, turned
#   into broadcast-style motion clips. No real wrestler is depicted.
# ============================================================

import os
import random
import re
import shutil
import time
import urllib.parse

# Every good ring shot is kept on the runner and reused when the free image
# services are down, so videos never lose their arena shots
_DATA_DIR = os.environ.get("YT_BOT_DATA_DIR") or os.path.expanduser("~/youtube_bot_data")
RING_LIBRARY = os.path.join(_DATA_DIR, "ring_shots")
LIBRARY_MAX = 120

# Big-show look: squared ring, ramp, Titantron, pyro, packed arena
ARENA = ("cinematic professional wrestling broadcast photograph, huge sold-out arena at night, "
         "squared ring with red white and blue ropes, giant LED screen and entrance ramp in the "
         "background, dramatic spotlights, pyro sparks, flashing fan phone cameras")
# Modern mega-show look (AEW-style, no brand shown): black-and-gold ring, stadium stage
ARENA_ALT = ("cinematic professional wrestling broadcast photograph, modern wrestling mega-show "
             "in a packed stadium at night, squared ring with black and gold ropes, enormous "
             "curved LED stage and golden pyro fountains, dramatic haze, confetti in the air")
# MMA look (UFC-style, no brand shown): dark arena, black octagon cage
ARENA_MMA = ("cinematic mixed martial arts broadcast photograph, dark packed arena, black "
             "octagon cage with padded fence, bright white light cone over the bare canvas, "
             "dramatic haze, flashing fan phone cameras in the dark")
# Original characters only; faces away from camera or blurred by motion so no
# real person is ever depicted
PEOPLE = ("two original fictional pro wrestlers with generic looks, no real person, "
          "faces turned away from camera or hidden by motion blur")
PEOPLE_MMA = ("two original fictional mixed martial arts fighters in plain unbranded shorts "
              "and fight gloves, generic looks, no real person, faces turned away from camera "
              "or hidden by motion blur")
SUFFIX = "hyper detailed, explosive dynamic action, hard-camera angle, photorealistic, 16:9"

ACTIONS = [
    "one wrestler lifting the other high for a vertical suplex in the center of the ring",
    "a wrestler diving off the top turnbuckle onto his opponent, mid-air",
    "a running clothesline connecting, the opponent flipping backwards",
    "a powerbomb, the opponent crashing onto the mat, ring shaking",
    "a spear tackle through the middle ropes at full speed",
    "a wrestler slamming the opponent through a folding table at ringside",
    "a steel cage match, one wrestler climbing the cage wall while the other pulls him down",
    "a ladder match, a wrestler reaching for the championship belt hanging above the ring",
    "the referee counting a pinfall, hand slapping the mat, crowd on their feet",
    "a chokeslam, the opponent held high by the throat before the slam",
    "a wrestler rebounding off the ropes at full speed toward the opponent",
    "a submission hold locked in the middle of the ring, the opponent reaching for the ropes",
    "a wrestler standing on the top rope posing to the roaring crowd, pyro exploding",
    "both wrestlers trading heavy punches in the corner turnbuckle",
    "a superkick connecting to the jaw, sweat flying under the lights",
    "a wrestler holding the championship belt high as confetti falls",
    "a big boot in the center of the ring, the opponent going down",
    "a moonsault off the top rope, the wrestler upside down in mid-air",
    "a wrestler being thrown over the top rope to the floor, Royal Rumble style",
    "a brawl spilling through the crowd barricade at ringside",
]

ACTIONS_MMA = [
    "a flying knee connecting in mid-air inside the octagon",
    "a double-leg takedown slamming the opponent onto the canvas",
    "ground and pound from full mount near the cage fence",
    "an armbar locked in on the canvas, the opponent reaching out to tap",
    "a spinning head kick, sweat spraying under the lights",
    "both fighters pressed against the cage fence battling for position",
    "a rear naked choke sunk in at the center of the octagon",
    "a huge counter punch landing, the opponent falling backwards",
    "a fighter jumping onto the top of the cage, arms raised to the roaring crowd",
    "the referee diving in to wave off the fight as one fighter walks away victorious",
    "a superman punch launched off the cage fence",
    "a guillotine choke locked as the opponent shoots for a takedown",
]

_used = []


def next_action(hint: str = "", actions: list = None) -> str:
    """An action that fits the scene text when one does, else the next unused one."""
    actions = actions or ACTIONS
    low = str(hint or "").lower()
    for a in actions:
        key = a.split(",")[0]
        words = [w for w in re.findall(r"[a-z]+", key) if len(w) > 4]
        if a not in _used and any(w in low for w in words):
            _used.append(a)
            return a
    pool = [a for a in actions if a not in _used] or actions
    a = random.choice(pool)
    _used.append(a)
    return a


def _build_prompt(hint: str = "") -> tuple[str, str]:
    """Scene text picks the style (UFC octagon / AEW-style stadium / classic arena),
    otherwise the styles rotate so videos mix all three looks."""
    low = str(hint or "").lower()
    if re.search(r"\bmma\b|\bufc\b|octagon|cage fight|ground and pound", low):
        style = "mma"
    elif re.search(r"\baew\b|dynamite|collision|all in|all out|revolution", low):
        style = "alt"
    else:
        style = random.choice(["wwe", "wwe", "alt", "mma"])
    if style == "mma":
        arena, people, actions = ARENA_MMA, PEOPLE_MMA, ACTIONS_MMA
    elif style == "alt":
        arena, people, actions = ARENA_ALT, PEOPLE, ACTIONS
    else:
        arena, people, actions = ARENA, PEOPLE, ACTIONS
    action = next_action(hint, actions)
    return f"{arena}, {people}, {action}, {SUFFIX}", action


_pollinations_down = False  # 402/429 twice: stop asking this run


def _gen_pollinations(prompt: str) -> bytes | None:
    """Pollinations image bytes, trying smaller free-tier sizes before giving up."""
    global _pollinations_down
    if _pollinations_down:
        return None
    import requests
    strikes = 0
    for w, h in [(1920, 1080), (1280, 720), (1024, 576)]:
        url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:900])
               + f"?width={w}&height={h}&nologo=true&seed={random.randint(1, 999999)}")
        try:
            r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code in (402, 429):
                print(f"⚠️  Pollinations {r.status_code} at {w}x{h}, trying smaller...")
                strikes += 1
                if strikes >= 2:
                    _pollinations_down = True
                    print("⚠️  Pollinations paywalled/limited: skipping it for the rest of this run")
                    return None
                time.sleep(3)
                continue
            r.raise_for_status()
            if len(r.content) > 20000:
                return r.content
        except Exception as e:
            print(f"⚠️  Pollinations failed at {w}x{h}: {e}")
    return None


_horde_strikes = 0  # two misses: the queue is too slow today, stop waiting on it
_HORDE_HEADERS = {"apikey": "0000000000", "Client-Agent": "wrestling-ring-shots:1.0:anonymous"}
# anonymous key: anything over 576x576 needs kudos upfront (403 KudosUpfront),
# so stay inside the free budget; the image is upscaled to 1920x1080 later anyway
_HORDE_PARAMS = {"width": 576, "height": 320, "steps": 20, "n": 1, "sampler_name": "k_euler"}


def _gen_aihorde(prompt: str, wait_s: int = 150) -> bytes | None:
    """AI Horde (aihorde.net): free community image cluster, anonymous key.
    Slower (a queue), so it is the fallback, with a hard wait limit."""
    global _horde_strikes
    if _horde_strikes >= 2:
        return None
    import requests
    try:
        headers = _HORDE_HEADERS
        sub = requests.post("https://aihorde.net/api/v2/generate/async", timeout=30, headers=headers,
                            json={"prompt": prompt[:900], "nsfw": False, "censor_nsfw": True,
                                  "params": dict(_HORDE_PARAMS)})
        sub.raise_for_status()
        job = sub.json().get("id")
        if not job:
            return None
        t0 = time.time()
        while time.time() - t0 < wait_s:
            time.sleep(8)
            chk = requests.get(f"https://aihorde.net/api/v2/generate/check/{job}", timeout=30, headers=headers).json()
            if chk.get("done"):
                break
            if chk.get("faulted") or not (chk.get("is_possible", True)):
                return None
        else:
            requests.delete(f"https://aihorde.net/api/v2/generate/status/{job}", timeout=30, headers=headers)
            _horde_strikes += 1
            print(f"⚠️  AI Horde queue too slow (> {wait_s}s), gave up"
                  + (" - skipping it for the rest of this run" if _horde_strikes >= 2 else ""))
            return None
        st = requests.get(f"https://aihorde.net/api/v2/generate/status/{job}", timeout=30, headers=headers).json()
        gens = st.get("generations") or []
        if not gens:
            return None
        img = gens[0].get("img", "")
        if img.startswith("http"):
            r = requests.get(img, timeout=60)
            r.raise_for_status()
            data = r.content
        else:
            import base64
            data = base64.b64decode(img)
        return data if len(data) > 8000 else None  # 576x320 webp can be small
    except Exception as e:
        print(f"⚠️  AI Horde failed: {e}")
        return None


def _save_to_library(img_path: str):
    try:
        os.makedirs(RING_LIBRARY, exist_ok=True)
        dst = os.path.join(RING_LIBRARY, f"ring_{int(time.time())}_{random.randint(100, 999)}.jpg")
        shutil.copy2(img_path, dst)
        files = sorted((os.path.join(RING_LIBRARY, f) for f in os.listdir(RING_LIBRARY)), key=os.path.getmtime)
        for old in files[:max(0, len(files) - LIBRARY_MAX)]:
            os.remove(old)
    except Exception as e:
        print(f"⚠️  Ring library save failed: {e}")


_lib_used = []


LIB_PER_VIDEO = 4  # more would repeat the same shots video after video


def _library_image(img_path: str) -> bool:
    """Least-recently-used ring shot from earlier runs (never twice in one video,
    and at most LIB_PER_VIDEO per video so videos do not look alike)."""
    if len(_lib_used) >= LIB_PER_VIDEO:
        return False
    try:
        files = [os.path.join(RING_LIBRARY, f) for f in os.listdir(RING_LIBRARY) if f.endswith(".jpg")]
    except Exception:
        return False
    files = [p for p in files if p not in _lib_used]
    if not files:
        return False
    files.sort(key=os.path.getmtime)
    src = files[0]
    try:
        shutil.copy2(src, img_path)
        os.utime(src, None)  # mark as just used
        _lib_used.append(src)
        print(f"♻️  Ring shot from library: {os.path.basename(src)}")
        return True
    except Exception:
        return False


def _finish_image(img_path: str):
    """Trim the free-tier strip, keep 16:9, upscale to full HD."""
    try:
        from PIL import Image
        im = Image.open(img_path).convert("RGB")
        w, h = im.size
        nh = int(h * 0.94)
        nw = int(nh * 16 / 9)
        left = max(0, (w - nw) // 2)
        im.crop((left, 0, min(w, left + nw), nh)).resize((1920, 1080), Image.LANCZOS).save(
            img_path, "JPEG", quality=92)
    except Exception:
        pass


def make_ring_shot(out_dir: str, idx, hint: str = "", duration: float = 7.0) -> str | None:
    """One AI arena ring action shot as an mp4 motion clip, or None.
    Image comes from Pollinations, then AI Horde (both free), then the local
    library of earlier ring shots, so a paywalled service never blanks it."""
    try:
        os.makedirs(out_dir, exist_ok=True)
        img_path = os.path.join(out_dir, f"ring_{idx}.jpg")
        clip_path = os.path.join(out_dir, f"ring_{idx}.mp4")
        prompt, action = _build_prompt(hint)

        data = _gen_pollinations(prompt) or _gen_aihorde(prompt)
        if data:
            with open(img_path, "wb") as f:
                f.write(data)
            _finish_image(img_path)
            _save_to_library(img_path)
        elif not _library_image(img_path):
            print("⚠️  Ring shot skipped: no image service and empty library")
            return None

        from moviepy.editor import ImageClip
        clip = ImageClip(img_path).set_duration(duration)
        # Broadcast replay feel: alternate push-in and pull-out
        z0, z1 = (1.0, 1.12) if int(idx) % 2 == 0 else (1.12, 1.0)
        clip = clip.resize(lambda t: z0 + (z1 - z0) * t / duration)
        clip = clip.crop(x_center=clip.w / 2, y_center=clip.h / 2, width=1920, height=1080)
        clip.write_videofile(clip_path, fps=24, codec="libx264", preset="fast", audio=False, logger=None)
        clip.close()
        if os.path.exists(clip_path) and os.path.getsize(clip_path) > 50000:
            print(f"🎥 Ring shot: {os.path.basename(clip_path)} <- {action[:50]}")
            return clip_path
        raise RuntimeError("clip came out too small")
    except Exception as e:
        print(f"⚠️  Ring shot failed: {e}")
        return None


# ---- Library seeding -------------------------------------------------------
# The AI Horde anonymous queue is slow (often 10-30 min), too slow to wait on
# per scene. So jobs are submitted just before the long video render, and a
# daemon thread polls DURING the render (Horde deletes finished results after
# ~20 min, so waiting until the render ends would lose them). The images land
# in the library for FUTURE videos.
_seed_jobs = []
_seed_saved = 0


def seed_library_start(n: int = 2):
    """Fire-and-forget AI Horde jobs; a daemon thread saves them as they finish."""
    import requests
    for _ in range(n):
        prompt, action = _build_prompt()
        try:
            sub = requests.post("https://aihorde.net/api/v2/generate/async", timeout=30,
                                headers=_HORDE_HEADERS,
                                json={"prompt": prompt[:900], "nsfw": False, "censor_nsfw": True,
                                      "params": dict(_HORDE_PARAMS)})
            jid = sub.json().get("id") if sub.status_code == 202 else None
            if jid:
                _seed_jobs.append(jid)
            else:
                print(f"!  Horde seed refused ({sub.status_code}): {sub.text[:120]}")
                break
        except Exception as e:
            print(f"!  Horde seed submit failed: {e}")
            break
    if _seed_jobs:
        import threading
        threading.Thread(target=_seed_watch, daemon=True).start()
        print(f"*  {len(_seed_jobs)} AI Horde seed job(s) queued for the ring-shot library")


def _seed_watch(max_wait_s: int = 45 * 60):
    """Poll the seed jobs every minute and save each one the moment it is done."""
    global _seed_saved
    import requests
    pending = list(_seed_jobs)
    deadline = time.time() + max_wait_s
    while pending and time.time() < deadline:
        time.sleep(60)
        for job in list(pending):
            try:
                chk = requests.get(f"https://aihorde.net/api/v2/generate/check/{job}",
                                   timeout=30, headers=_HORDE_HEADERS).json()
                if chk.get("faulted") or not chk.get("is_possible", True):
                    pending.remove(job)
                    continue
                if not chk.get("done"):
                    continue
                st = requests.get(f"https://aihorde.net/api/v2/generate/status/{job}",
                                  timeout=30, headers=_HORDE_HEADERS).json()
                gens = st.get("generations") or []
                img = gens[0].get("img", "") if gens else ""
                data = None
                if img.startswith("http"):
                    r = requests.get(img, timeout=60)
                    if r.ok:
                        data = r.content
                elif img:
                    import base64
                    data = base64.b64decode(img)
                if data and len(data) > 8000:
                    tmp = os.path.join(_DATA_DIR, f"seed_{job[:8]}.jpg")
                    with open(tmp, "wb") as f:
                        f.write(data)
                    _finish_image(tmp)
                    _save_to_library(tmp)
                    os.remove(tmp)
                    _seed_saved += 1
                pending.remove(job)
            except Exception:
                pass  # transient network error: try again next minute
    for job in pending:  # give up on what never finished
        try:
            requests.delete(f"https://aihorde.net/api/v2/generate/status/{job}",
                            timeout=30, headers=_HORDE_HEADERS)
        except Exception:
            pass


def seed_library_collect():
    """After the render: report what the watcher thread banked."""
    _seed_jobs.clear()
    if _seed_saved:
        print(f"*  {_seed_saved} AI Horde ring shot(s) added to the library for future videos")

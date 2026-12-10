# ============================================================
#   RING_SHOTS.PY - AI "WWE-style" arena ring action shots (free)
#   The legal alternative to real WWE highlight footage: Pollinations
#   images of ORIGINAL, unnamed wrestlers in a big-arena ring, turned
#   into broadcast-style motion clips. No real wrestler is depicted.
# ============================================================

import os
import random
import re
import urllib.parse

# Big-show look: squared ring, ramp, Titantron, pyro, packed arena
ARENA = ("cinematic professional wrestling broadcast photograph, huge sold-out arena at night, "
         "squared ring with red white and blue ropes, giant LED screen and entrance ramp in the "
         "background, dramatic spotlights, pyro sparks, flashing fan phone cameras")
# Original characters only; faces away from camera or blurred by motion so no
# real person is ever depicted
PEOPLE = ("two original fictional pro wrestlers with generic looks, no real person, "
          "faces turned away from camera or hidden by motion blur")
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

_used = []


def next_action(hint: str = "") -> str:
    """An action that fits the scene text when one does, else the next unused one."""
    low = str(hint or "").lower()
    for a in ACTIONS:
        key = a.split(",")[0]
        words = [w for w in re.findall(r"[a-z]+", key) if len(w) > 4]
        if a not in _used and any(w in low for w in words):
            _used.append(a)
            return a
    pool = [a for a in ACTIONS if a not in _used] or ACTIONS
    a = random.choice(pool)
    _used.append(a)
    return a


def make_ring_shot(out_dir: str, idx, hint: str = "", duration: float = 7.0) -> str | None:
    """One AI arena ring action shot as an mp4 motion clip, or None."""
    try:
        import requests
        os.makedirs(out_dir, exist_ok=True)
        img_path = os.path.join(out_dir, f"ring_{idx}.jpg")
        clip_path = os.path.join(out_dir, f"ring_{idx}.mp4")
        action = next_action(hint)
        prompt = f"{ARENA}, {PEOPLE}, {action}, {SUFFIX}"
        url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt[:900])
               + f"?width=1920&height=1080&nologo=true&seed={random.randint(1, 999999)}")
        r = requests.get(url, timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        if len(r.content) < 20000:
            raise RuntimeError("image too small")
        with open(img_path, "wb") as f:
            f.write(r.content)
        try:  # trim the free-tier strip, keep 16:9
            from PIL import Image
            im = Image.open(img_path).convert("RGB")
            w, h = im.size
            nh = int(h * 0.94)
            nw = int(nh * 16 / 9)
            left = max(0, (w - nw) // 2)
            im.crop((left, 0, min(w, left + nw), nh)).resize((1920, 1080)).save(img_path, quality=92)
        except Exception:
            pass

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

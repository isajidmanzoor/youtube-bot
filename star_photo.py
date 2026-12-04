# ============================================================
#   STAR_PHOTO.PY — Real wrestler photos, legally.
#   Wikipedia lead images are freely licensed (CC) fan photos:
#   free to use commercially WITH attribution, which we add to
#   the video description automatically. No scraping of WWE's
#   copyrighted promo shots, no AI images of real people.
# ============================================================

import os
import re

# Names we look for in the video's title/topic (longest names first at match time)
STAR_NAMES = [
    "Roman Reigns", "The Rock", "Brock Lesnar", "John Cena", "Cody Rhodes",
    "Seth Rollins", "CM Punk", "Drew McIntyre", "Gunther", "Randy Orton",
    "AJ Styles", "LA Knight", "Jey Uso", "Jimmy Uso", "Solo Sikoa",
    "Kevin Owens", "Sami Zayn", "Finn Balor", "Damian Priest", "Dominik Mysterio",
    "Rey Mysterio", "Rhea Ripley", "Becky Lynch", "Charlotte Flair", "Bianca Belair",
    "Bayley", "Liv Morgan", "Tiffany Stratton", "Jade Cargill", "Nia Jax",
    "Jon Moxley", "Kenny Omega", "Will Ospreay", "Hangman Adam Page", "MJF",
    "Swerve Strickland", "Orange Cassidy", "Darby Allin", "Adam Cole", "Chris Jericho",
    "Toni Storm", "Mercedes Mone", "Sting", "The Undertaker", "Triple H",
    "Stone Cold Steve Austin", "Hulk Hogan", "Ric Flair", "Goldberg", "Bobby Lashley",
    "Bron Breakker", "Jacob Fatu", "Oba Femi", "Ilja Dragunov", "Penta",
]

# Ring names whose Wikipedia article has a different title
WIKI_TITLES = {
    "The Rock": "Dwayne Johnson",
    "Sting": "Sting (wrestler)",
    "Goldberg": "Bill Goldberg",
    "Gunther": "Gunther (wrestler)",
    "Bayley": "Bayley (wrestler)",
    "Penta": "Penta (wrestler)",
    "MJF": "MJF (wrestler)",
    "Hangman Adam Page": "Adam Page",
    "Stone Cold Steve Austin": "Stone Cold Steve Austin",
}

# Stars whose Wikipedia lead photo is unsuitable for a thumbnail (e.g. a rude
# gesture that gets videos age-limited / demonetized): use this Commons file instead.
PHOTO_OVERRIDES = {
    "Jon Moxley": "Jon Moxley International Champion.jpg",
}

_API = "https://en.wikipedia.org/w/api.php"
_HEADERS = {"User-Agent": "wrestling-fan-bot/1.0 (youtube thumbnail attribution; contact via channel)"}


def find_star(text: str) -> str | None:
    """First star whose full name appears in the text (longest names win)."""
    text = str(text or "")
    shouting = text.isupper()  # thumbnail text is ALL CAPS
    for name in sorted(STAR_NAMES, key=len, reverse=True):
        # "The Rock" / "The Undertaker" only as proper names, so a plain phrase
        # like "the rock bottom" never pulls a real person's photo
        flags = re.IGNORECASE if (shouting or not name.startswith("The ")) else 0
        if re.search(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", text, flags):
            return name
    return None


def rank_stars(text: str) -> list:
    """Every star named in the text, most-mentioned first."""
    text = str(text or "")
    counts = {}
    for name in STAR_NAMES:
        flags = 0 if name.startswith("The ") else re.IGNORECASE
        n = len(re.findall(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", text, flags))
        if n:
            counts[name] = n
    return sorted(counts, key=lambda k: -counts[k])


# Last resort when a video names no one we know: the promotion's top faces
HEADLINERS = {
    "aew": ["Jon Moxley", "Kenny Omega", "Will Ospreay", "MJF", "Swerve Strickland"],
    "wwe": ["Roman Reigns", "Cody Rhodes", "John Cena", "Brock Lesnar", "CM Punk", "Seth Rollins"],
    "classic": ["Stone Cold Steve Austin", "The Undertaker", "The Rock", "Hulk Hogan", "Ric Flair"],
}


def pick_star_photo(featured: str = "", thumbnail_text: str = "", title: str = "",
                    topic: str = "", script: str = "", promotion: str = ""):
    """(star, photo_path, credit) - always tries hard to find a face.
    Order: the script's featured superstar, names in thumbnail/title/topic,
    most-mentioned in the script, then the promotion's headliners."""
    candidates = []
    for t in (featured, thumbnail_text, title, topic):
        s = find_star(t)
        if s:
            candidates.append(s)
    candidates += rank_stars(script)
    p = f"{promotion} {topic} {title}".lower()
    key = "aew" if ("aew" in p or "dynamite" in p or "collision" in p) else \
          "classic" if ("wwf" in p or "attitude era" in p or "legend" in p) else "wwe"
    import random as _r
    # Fallback faces: stars not shown lately come first, so the channel's
    # thumbnails rotate through the roster instead of repeating one face
    recent = recent_stars(6)
    pool = _r.sample(HEADLINERS[key], len(HEADLINERS[key]))
    candidates += sorted(pool, key=lambda s: s in recent)
    seen = set()
    for star in candidates:
        if star in seen:
            continue
        seen.add(star)
        path, credit, file_name = fetch_star_photo(star)
        if path and credit:
            record_star_use(star, file_name)
            return star, path, credit
        if len(seen) >= 8:
            break
    return None, None, None


def make_star_clip(photo_path: str, out_path: str, duration: float = 6.0):
    """Turn the star's licensed photo into a 1920x1080 broadcast shot:
    blurred, darkened copy as background, sharp photo centered, slow push-in.
    Returns the mp4 path or None."""
    try:
        from PIL import Image, ImageFilter, ImageEnhance
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        im = Image.open(photo_path).convert("RGB")
        bg = im.copy()
        scale = max(1920 / bg.width, 1080 / bg.height)
        bg = bg.resize((int(bg.width * scale) + 1, int(bg.height * scale) + 1))
        left, top = (bg.width - 1920) // 2, (bg.height - 1080) // 2
        bg = bg.crop((left, top, left + 1920, top + 1080)).filter(ImageFilter.GaussianBlur(28))
        bg = ImageEnhance.Brightness(bg).enhance(0.45)
        fg_scale = 1000 / im.height
        fg = im.resize((int(im.width * fg_scale), 1000))
        if fg.width > 1800:
            fg = fg.crop(((fg.width - 1800) // 2, 0, (fg.width - 1800) // 2 + 1800, 1000))
        bg.paste(fg, ((1920 - fg.width) // 2, 40))
        frame_path = os.path.splitext(out_path)[0] + ".jpg"
        bg.save(frame_path, quality=92)

        from moviepy.editor import ImageClip
        clip = ImageClip(frame_path).set_duration(duration)
        clip = clip.resize(lambda t: 1.0 + 0.05 * t / duration)
        clip = clip.crop(x_center=clip.w / 2, y_center=clip.h / 2, width=1920, height=1080)
        clip.write_videofile(out_path, fps=24, codec="libx264", preset="fast", audio=False, logger=None)
        clip.close()
        if os.path.exists(out_path) and os.path.getsize(out_path) > 30000:
            return out_path
    except Exception as e:
        print(f"⚠️  Star clip failed: {e}")
    return None


def _strip_html(s: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", str(s or "")).split())


# Which stars / photos were used lately, so thumbnails don't look the same twice
_DATA_DIR = os.environ.get("YT_BOT_DATA_DIR") or os.path.expanduser("~/youtube_bot_data")
USAGE_FILE = os.path.join(_DATA_DIR, "star_usage.json")
_FREE_LICENSE = re.compile(r"^(cc[ -]|cc0|public domain|pd)", re.I)


def _load_usage() -> dict:
    try:
        import json
        with open(USAGE_FILE, encoding="utf-8") as f:
            u = json.load(f)
        u.setdefault("stars", []); u.setdefault("photos", {})
        return u
    except Exception:
        return {"stars": [], "photos": {}}


def _save_usage(u: dict):
    try:
        import json
        os.makedirs(_DATA_DIR, exist_ok=True)
        with open(USAGE_FILE, "w", encoding="utf-8") as f:
            json.dump(u, f, indent=1)
    except Exception:
        pass


def recent_stars(n: int = 6) -> list:
    """Stars featured in the last n videos (newest last)."""
    return _load_usage()["stars"][-n:]


def record_star_use(name: str, file_name: str):
    u = _load_usage()
    u["stars"] = (u["stars"] + [name])[-40:]
    u["photos"][name] = ([f for f in u["photos"].get(name, []) if f != file_name] + [file_name])[-20:]
    _save_usage(u)


def _candidate_files(name: str, requests) -> list:
    """Photo files of this one wrestler: hand-picked/lead image first, then the
    other solo photos used in their Wikipedia article."""
    title = WIKI_TITLES.get(name, name)
    r = requests.get(_API, params={
        "action": "query", "format": "json", "redirects": 1,
        "prop": "pageimages|images", "piprop": "name", "imlimit": 60, "titles": title,
    }, headers=_HEADERS, timeout=30)
    r.raise_for_status()
    page = next(iter(((r.json().get("query") or {}).get("pages") or {}).values()), {})
    files = []
    if name in PHOTO_OVERRIDES:
        files.append(PHOTO_OVERRIDES[name])
    elif page.get("pageimage"):
        files.append(page["pageimage"].replace("_", " "))
    key = name.split()[-1].lower()
    for img in page.get("images") or []:
        f = img.get("title", "").split(":", 1)[-1]
        low = f.lower()
        if not re.search(r"\.(jpe?g|png)$", low) or not re.search(rf"(?<![a-z]){re.escape(key)}(?![a-z])", low):
            continue
        # solo shots only: no "vs", tag teams, couples, groups
        if re.search(r"\bvs\.?\b|\band\b|&|\bwith\b|-\w+\s", low):
            continue
        if f not in files:
            files.append(f)
    return files[:12]


def fetch_star_photo(name: str, cache_dir: str = "output/thumbnails/_star_cache"):
    """(photo_path, credit_line, file_name) for a freely licensed photo of the
    wrestler, rotating through their photos so thumbnails stay unique.
    (None, None, None) if nothing free is found. The credit MUST go in the description."""
    try:
        import requests

        os.makedirs(cache_dir, exist_ok=True)
        files = _candidate_files(name, requests)
        if not files:
            return None, None, None
        # Least recently used photo first
        used = _load_usage()["photos"].get(name, [])
        files.sort(key=lambda f: (used.index(f) + 1) if f in used else 0)

        r = requests.get(_API, params={
            "action": "query", "format": "json",
            "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 1200,
            "titles": "|".join(f"File:{f}" for f in files),
        }, headers=_HEADERS, timeout=30)
        r.raise_for_status()
        q = r.json().get("query") or {}
        norm = {n["to"]: n["from"] for n in q.get("normalized") or []}
        info_by_file = {}
        for p in (q.get("pages") or {}).values():
            t = norm.get(p.get("title"), p.get("title", ""))
            info_by_file[t.split(":", 1)[-1].replace("_", " ")] = (p.get("imageinfo") or [{}])[0]

        for f in files:
            ii = info_by_file.get(f.replace("_", " ")) or {}
            meta = ii.get("extmetadata") or {}
            license_name = _strip_html(meta.get("LicenseShortName", {}).get("value"))
            thumb = ii.get("thumburl") or ii.get("url")
            if not thumb or not _FREE_LICENSE.match(license_name or ""):
                continue  # skip fair-use / unknown-license files
            artist = _strip_html(meta.get("Artist", {}).get("value")) or "Wikimedia contributor"
            slug = re.sub(r"[^a-z0-9]+", "_", f.lower()).strip("_")[:80]
            photo_path = os.path.join(cache_dir, f"{slug}.jpg")
            if not (os.path.exists(photo_path) and os.path.getsize(photo_path) > 10000):
                img = requests.get(thumb, headers=_HEADERS, timeout=60)
                if img.status_code != 200 or len(img.content) < 10000:
                    continue
                with open(photo_path, "wb") as fh:
                    fh.write(img.content)
            credit = f"Photo of {name}: {artist[:80]}, {license_name}, via Wikimedia Commons"
            print(f"📷 Star photo: {name} <- {f} ({license_name})")
            return photo_path, credit, f
        return None, None, None
    except Exception as e:
        print(f"⚠️  Star photo failed for {name}: {e}")
        return None, None, None

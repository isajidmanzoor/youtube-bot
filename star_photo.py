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
    candidates += _r.sample(HEADLINERS[key], len(HEADLINERS[key]))
    seen = set()
    for star in candidates:
        if star in seen:
            continue
        seen.add(star)
        path, credit = fetch_star_photo(star)
        if path and credit:
            return star, path, credit
        if len(seen) >= 8:
            break
    return None, None, None


def _strip_html(s: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", str(s or "")).split())


def fetch_star_photo(name: str, cache_dir: str = "output/thumbnails/_star_cache"):
    """(photo_path, credit_line) for the wrestler's freely licensed Wikipedia image,
    or (None, None). The credit line MUST go into the video description."""
    try:
        import requests

        os.makedirs(cache_dir, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        photo_path = os.path.join(cache_dir, f"{slug}.jpg")
        credit_path = os.path.join(cache_dir, f"{slug}.credit.txt")
        if os.path.exists(photo_path) and os.path.exists(credit_path):
            with open(credit_path, encoding="utf-8") as f:
                return photo_path, f.read().strip()

        # 1) The page's lead image (Wikipedia biographies require freely licensed photos)
        r = requests.get(_API, params={
            "action": "query", "format": "json", "redirects": 1,
            "prop": "pageimages", "piprop": "thumbnail|name", "pithumbsize": 1200,
            "titles": WIKI_TITLES.get(name, name),
        }, headers=_HEADERS, timeout=30)
        r.raise_for_status()
        pages = (r.json().get("query") or {}).get("pages") or {}
        page = next(iter(pages.values()), {})
        thumb = (page.get("thumbnail") or {}).get("source")
        file_name = page.get("pageimage")
        if not thumb or not file_name:
            return None, None

        # 2) Its license + author, for the attribution line
        artist, license_name = "Wikimedia contributor", "CC"
        try:
            r2 = requests.get(_API, params={
                "action": "query", "format": "json",
                "prop": "imageinfo", "iiprop": "extmetadata",
                "titles": f"File:{file_name}",
            }, headers=_HEADERS, timeout=30)
            info = next(iter(((r2.json().get("query") or {}).get("pages") or {}).values()), {})
            meta = ((info.get("imageinfo") or [{}])[0]).get("extmetadata") or {}
            artist = _strip_html(meta.get("Artist", {}).get("value")) or artist
            license_name = _strip_html(meta.get("LicenseShortName", {}).get("value")) or license_name
        except Exception:
            pass

        img = requests.get(thumb, headers=_HEADERS, timeout=60)
        img.raise_for_status()
        if len(img.content) < 10000:
            return None, None
        with open(photo_path, "wb") as f:
            f.write(img.content)

        credit = f"Thumbnail photo of {name}: {artist[:80]}, {license_name}, via Wikimedia Commons"
        with open(credit_path, "w", encoding="utf-8") as f:
            f.write(credit)
        print(f"📷 Star photo: {name} ({license_name})")
        return photo_path, credit
    except Exception as e:
        print(f"⚠️  Star photo failed for {name}: {e}")
        return None, None

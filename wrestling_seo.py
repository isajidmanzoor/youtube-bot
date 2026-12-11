# ============================================================
#   WRESTLING_SEO.PY - WWE / AEW search metadata
#   Works out which promotion and show a video is really about
#   (from its superstar and headline) and builds the tags,
#   hashtags and keywords fans actually type into YouTube.
# ============================================================

import re
from datetime import datetime

# Current roster home (as of late 2026) - only used for search keywords
AEW_STARS = {
    "Jon Moxley", "Kenny Omega", "Will Ospreay", "Hangman Adam Page", "MJF",
    "Swerve Strickland", "Orange Cassidy", "Darby Allin", "Adam Cole",
    "Chris Jericho", "Toni Storm", "Mercedes Mone", "Sting",
}

# Ring names and nicknames fans search for alongside the real name
NICKNAMES = {
    "Roman Reigns": "Tribal Chief", "Cody Rhodes": "American Nightmare",
    "Brock Lesnar": "The Beast", "CM Punk": "Best in the World",
    "Seth Rollins": "The Visionary", "Randy Orton": "The Viper",
    "Gunther": "Ring General", "Rhea Ripley": "Mami",
    "The Undertaker": "Deadman", "The Rock": "The Great One",
    "Hulk Hogan": "Hulkamania",
    "Ric Flair": "Nature Boy", "John Cena": "Never Give Up",
    "AJ Styles": "Phenomenal One", "Drew McIntyre": "Scottish Warrior",
    "Kenny Omega": "The Cleaner", "Will Ospreay": "Aerial Assassin",
    "Becky Lynch": "The Man", "Charlotte Flair": "The Queen",
    "Triple H": "The Game",
}

# (pattern in the headline, show name for tags, hashtag, promotion)
SHOWS = [
    (r"\braw\b", "WWE Raw", "WWERaw", "WWE"),
    (r"\bsmack ?down\b", "WWE SmackDown", "SmackDown", "WWE"),
    (r"\bnxt\b", "WWE NXT", "WWENXT", "WWE"),
    (r"\bwrestle ?mania\b", "WrestleMania", "WrestleMania", "WWE"),
    (r"\bsummer ?slam\b", "SummerSlam", "SummerSlam", "WWE"),
    (r"\broyal rumble\b", "Royal Rumble", "RoyalRumble", "WWE"),
    (r"\bsurvivor series\b", "Survivor Series", "SurvivorSeries", "WWE"),
    (r"\bsaturday night'?s main event\b", "Saturday Nights Main Event", "SNME", "WWE"),
    (r"\belimination chamber\b", "Elimination Chamber", "EliminationChamber", "WWE"),
    (r"\bmoney in the bank\b", "Money in the Bank", "MITB", "WWE"),
    (r"\bdynamite\b", "AEW Dynamite", "AEWDynamite", "AEW"),
    (r"\bcollision\b", "AEW Collision", "AEWCollision", "AEW"),
    (r"\ball in\b", "AEW All In", "AEWAllIn", "AEW"),
    (r"\bfull gear\b", "AEW Full Gear", "AEWFullGear", "AEW"),
    (r"\bdouble or nothing\b", "AEW Double or Nothing", "AEWDoN", "AEW"),
    (r"\bworlds end\b", "AEW Worlds End", "AEWWorldsEnd", "AEW"),
    (r"\battitude era\b", "Attitude Era", "AttitudeEra", "WWE"),
    (r"\bmonday night wars?\b", "Monday Night Wars", "MondayNightWars", "WWE"),
]

BRAND_TAGS = {
    "WWE": ["wwe", "wwe news", "wwe raw", "wwe smackdown"],
    "AEW": ["aew", "aew news", "aew dynamite", "aew collision"],
}


def camel(text: str) -> str:
    return "".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", str(text)))


def star_brand(star: str) -> str | None:
    if not star:
        return None
    return "AEW" if star in AEW_STARS else "WWE"


def build(star: str | None, headline: str) -> dict:
    """Promotion, show, tags and hashtags for a video about `star` / `headline`."""
    low = str(headline or "").lower()
    show = show_tag = None
    show_brand = None
    for pat, name, tag, brand in SHOWS:
        if re.search(pat, low):
            show, show_tag, show_brand = name, tag, brand
            break
    named = "AEW" if re.search(r"\baew\b|all elite", low) else ("WWE" if re.search(r"\bwwe\b|\bwwf\b", low) else None)
    # The star's own roster wins: an MJF video is AEW even when the headline says WWE
    brand = star_brand(star) or named or show_brand or "WWE"
    year = datetime.now().year

    tags, hashtags = [], []
    if star:
        tags += [star, f"{star} {brand.lower()}"]
        if star in NICKNAMES:
            tags.append(f"{star} {NICKNAMES[star]}")
        if low.startswith("the full story"):
            tags.append(f"{star} news")
        hashtags.append(camel(star))
    hashtags.append(brand)
    if show:
        tags.append(show.lower())
        hashtags.append(show_tag)
    tags += BRAND_TAGS[brand] + [f"{brand.lower()} {year}", "pro wrestling"]
    return {"brand": brand, "show": show, "tags": tags, "hashtags": hashtags}

# ============================================================
#   SPONSOR.PY — "Winner's Picks": the channel's sponsor spot
#   Every video gets a short spoken plug for the partner store,
#   a lower-third on screen while it is said, and the store's
#   links in the description and the pinned comment.
#   Turn it off with SPONSOR_ENABLED=0; change the store with
#   the SPONSOR_* environment variables.
# ============================================================

import os
import random
import re
from urllib.parse import urlparse

ENABLED = os.getenv("SPONSOR_ENABLED", "1").strip().lower() not in ("0", "false", "no", "off")
NAME = os.getenv("SPONSOR_NAME", "Vaxaura").strip()
SITE = os.getenv("SPONSOR_URL", "https://vaxaura.com/").strip()
# Google Maps listing (reviews): the place's CID link never expires
MAPS = os.getenv("SPONSOR_MAPS_URL", "https://maps.google.com/?cid=10472579086988315895").strip()
WHAT = os.getenv("SPONSOR_WHAT", "jewellery, cosmetics and perfumes").strip()
PERKS = os.getenv("SPONSOR_PERKS", "free shipping and cash on delivery across Pakistan").strip()
RATING = os.getenv("SPONSOR_RATING", "5.0 stars on Google").strip()
SEGMENT = "Winner's Picks"

DOMAIN = (urlparse(SITE).netloc or SITE).replace("www.", "")


def _spoken_site():
    """'vaxaura.com' -> 'Vaxaura dot com' so the voice reads it naturally."""
    host = DOMAIN.split(":")[0]
    parts = host.split(".")
    if len(parts) >= 2:
        return f"{NAME} dot {' dot '.join(parts[1:])}"
    return NAME


_LINES = [
    "[COLOR] Quick word before the bell: tonight's {seg} come from {name}, rated {rating}, for {what}, "
    "with {perks}. The link is in the description, so treat yourself like a champion.",
    "[PBP] And now, the {seg}, presented by {name}. Champions deserve champion-level {what}, and {name}'s customers "
    "gave it {rating}. Find {site} in the description: {perks}.",
    "[COLOR] It is {seg} time. If you want to look like you just won the belt, {name} has the {what}, "
    "rated {rating}, with {perks}. Link in the description.",
    "[PBP] Before the final word, the {seg}: {name}, the store our viewers rated {rating}, for {what}. "
    "{perks_cap}, link in the description.",
]


def spoken_line(tagged: bool = True, seed=None) -> str:
    """One sponsor paragraph for the script. `tagged` keeps the [PBP]/[COLOR] booth tag."""
    rng = random.Random(seed) if seed is not None else random
    line = rng.choice(_LINES).format(seg=SEGMENT, name=NAME, rating=RATING, what=WHAT, perks=PERKS,
                                     perks_cap=PERKS[:1].upper() + PERKS[1:], site=_spoken_site())
    return line if tagged else re.sub(r"^\[(PBP|COLOR)\]\s*", "", line)


def is_sponsor_paragraph(text: str) -> bool:
    low = str(text).lower()
    return SEGMENT.lower() in low and NAME.lower() in low


def strip(script: str) -> str:
    """The script without its sponsor paragraph (for uniqueness checks)."""
    paras = re.split(r"\n\s*\n", str(script))
    kept = [p for p in paras if not is_sponsor_paragraph(p)]
    return "\n\n".join(kept) if len(kept) != len(paras) else str(script)


def inject(script: str, seed=None) -> str:
    """Put the sponsor paragraph right before the closing call to action.

    The last paragraph normally ends with "comment ... subscribe"; the sponsor
    spot goes just before those sentences, so the payoff is already delivered
    and the video still closes on the channel's own call to action.
    """
    if not ENABLED or not script or is_sponsor_paragraph(script):
        return script
    script = script.rstrip()
    tagged = bool(re.search(r"\[(PBP|COLOR)\]", script))
    plug = spoken_line(tagged, seed)
    paras = re.split(r"(\n\s*\n)", script)        # keep the separators
    last = paras[-1]
    sentences = re.split(r"(?<=[.!?])\s+", last.strip())
    cut = len(sentences)
    while cut > 1 and re.search(r"\b(comment|subscribe|like the video|next breakdown)\b", sentences[cut - 1], re.I):
        cut -= 1
    if cut == len(sentences) or cut == 0:
        return script + "\n\n" + plug
    before, after = " ".join(sentences[:cut]), " ".join(sentences[cut:])
    tag = "[PBP] " if tagged else ""
    paras[-1] = before + "\n\n" + plug + "\n\n" + tag + after
    return "".join(paras)


def chyron() -> str:
    return f"{SEGMENT.upper()} · {DOMAIN.upper()}"


def caption() -> str:
    return f"{DOMAIN} · {RATING} · {PERKS}"[:70]


def spot(spoken_script: str, word_times, total_dur: float, hold: float = 9.0):
    """(start, duration) of the sponsor line in the audio, or None.

    `word_times` is the voice generator's [(seconds, word), ...]; without it
    the words are spread over the audio like scene_sync does.
    """
    if not ENABLED or not spoken_script or total_dur <= 0:
        return None
    para = next((p for p in re.split(r"\n\s*\n", spoken_script) if is_sponsor_paragraph(p)), None)
    if not para:
        return None
    try:
        from scene_sync import _estimate_word_times, _find_phrase, _tokens
        timed = list(word_times or []) or _estimate_word_times(spoken_script, total_dur)
        tokens, times = [], []
        for t, w in timed:
            for tok in _tokens(w):
                tokens.append(tok)
                times.append(float(t))
        idx = _find_phrase(tokens, para, 0)
        if idx is None:
            return None
        start = max(0.0, times[idx] - 0.2)
        n_words = len(_tokens(para))
        end = times[min(len(times) - 1, idx + n_words)] if idx + n_words < len(times) else total_dur
        return (start, max(hold, min(end - start, 16.0)))
    except Exception:
        return None


def description_block() -> str:
    if not ENABLED:
        return ""
    return (f"💎 {SEGMENT.upper()} — presented by {NAME}\n"
            f"{WHAT[:1].upper() + WHAT[1:]} · {RATING} · {PERKS}\n"
            f"🛍️ Shop: {SITE}\n"
            f"📍 Reviews on Google Maps: {MAPS}\n"
            f"({NAME} is this channel's partner store; this video includes a promotion for it.)\n\n")


def has_link(description: str) -> bool:
    return DOMAIN.lower() in str(description or "").lower()


def add_to_description(description: str) -> str:
    """An existing description with the sponsor block added after its first
    paragraph (the first lines show in search, so they stay first). Unchanged
    when the link is already there or the sponsor is off."""
    desc = str(description or "")
    if not ENABLED or has_link(desc):
        return desc
    block = description_block().rstrip()
    parts = re.split(r"\n\s*\n", desc.strip(), maxsplit=1)
    if len(parts) == 2 and parts[0].strip():
        return f"{parts[0].strip()}\n\n{block}\n\n{parts[1].strip()}"
    if desc.strip():
        return f"{desc.strip()}\n\n{block}"
    return block


def comment_line() -> str:
    if not ENABLED:
        return ""
    return f"\n💎 {SEGMENT} by {NAME} ({RATING}): {SITE}"


def comment_text() -> str:
    """A stand-alone owner comment for videos uploaded before the sponsor spot."""
    if not ENABLED:
        return ""
    return (f"💎 {SEGMENT} by {NAME} ({RATING}): {SITE}\n"
            f"📍 Reviews on Google Maps: {MAPS}\n"
            f"{WHAT[:1].upper() + WHAT[1:]} · {PERKS}")

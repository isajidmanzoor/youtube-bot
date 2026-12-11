# ============================================================
#   VIDEO_FETCHER.PY — Pexels se stock videos download karo
# ============================================================

import json
import requests
import os
import shutil
import time
import random
import re
from config import PEXELS_API_KEY

# Words in a Pexels video page slug (pexels.com/video/two-men-wrestling-on-a-mat-123/)
# that prove the clip really shows fighting, not a gym, a crowd or a sunset.
# Channel owner: WRESTLING and UFC/MMA style fights (no boxing, sumo, kids...)
FIGHT_WORDS = re.compile(
    r"wrestl|\bmma\b|\bufc\b|mixed-martial|grappl|takedown|jiu-jitsu|jujitsu|"
    r"octagon|cage|submission|chokehold|body-slam|suplex|fight|sparr|combat|"
    r"brawl|martial-art|punch|kick|judo")
NOT_FIGHT = re.compile(r"sumo|arm-wrestl|thumb-wrestl|box(ing|er)|pillow|snowball|food-fight|firefight|"
                       r"punching-bag|heavy-bag|"
                       r"(?<![a-z])(toys?|pupp(y|ies)|dogs?|cats?|birds?|kids?|child|children|"
                       r"cartoon|games?|ball|football|soccer|basketball|bag|boots)(?![a-z])")

# Persistent data on the runner (survives between runs)
_DATA_DIR = os.environ.get("YT_BOT_DATA_DIR") or os.path.expanduser("~/youtube_bot_data")
FIGHT_LIBRARY = os.path.join(_DATA_DIR, "fight_clips")   # every fight clip ever downloaded
LIBRARY_MAX = 200
SEARCH_CACHE = os.path.join(_DATA_DIR, "pexels_search_cache.json")
CACHE_TTL = 3 * 24 * 3600
_rate_limited = False  # Pexels said 429: no more API calls this run


def is_fight_clip(video: dict) -> bool:
    url = str(video.get("url", "")).lower()
    return bool(FIGHT_WORDS.search(url)) and not NOT_FIGHT.search(url)


def _load_cache() -> dict:
    try:
        with open(SEARCH_CACHE) as f:
            return json.load(f)
    except Exception:
        return {}


def _search(params: dict, headers: dict):
    """One Pexels search page, cached for 3 days so repeat searches cost no API
    quota. Returns the response JSON, or None when Pexels is unavailable."""
    global _rate_limited
    key = f"{params['query']}|{params['page']}|{params['per_page']}"
    cache = _load_cache()
    hit = cache.get(key)
    if hit and time.time() - hit.get("at", 0) < CACHE_TTL:
        return hit["data"]
    if _rate_limited:
        return hit["data"] if hit else None
    try:
        r = requests.get("https://api.pexels.com/videos/search", headers=headers, params=params, timeout=30)
        if r.status_code == 429:
            _rate_limited = True
            print("⚠️  Pexels rate limit hit: using cached searches and the local fight library")
            return hit["data"] if hit else None
        r.raise_for_status()
        data = r.json()
    except Exception as e:
        print(f"❌ Pexels API error: {e}")
        return hit["data"] if hit else None
    try:
        os.makedirs(_DATA_DIR, exist_ok=True)
        cache[key] = {"at": time.time(), "data": data}
        # keep the cache small: newest 400 pages
        if len(cache) > 400:
            for k in sorted(cache, key=lambda k: cache[k].get("at", 0))[:len(cache) - 400]:
                cache.pop(k, None)
        with open(SEARCH_CACHE, "w") as f:
            json.dump(cache, f)
    except Exception:
        pass
    return data


def _save_to_library(path: str):
    try:
        os.makedirs(FIGHT_LIBRARY, exist_ok=True)
        dst = os.path.join(FIGHT_LIBRARY, os.path.basename(path))
        if not os.path.exists(dst):
            shutil.copy2(path, dst)
        files = sorted((os.path.join(FIGHT_LIBRARY, f) for f in os.listdir(FIGHT_LIBRARY)), key=os.path.getmtime)
        for old in files[:max(0, len(files) - LIBRARY_MAX)]:
            os.remove(old)
    except Exception as e:
        print(f"⚠️  Fight library save failed: {e}")


def library_fight_clips(num_clips: int, output_dir: str, exclude_ids: set = None) -> list[str]:
    """Fight clips from earlier runs, least recently used first. No API needed."""
    try:
        files = [os.path.join(FIGHT_LIBRARY, f) for f in os.listdir(FIGHT_LIBRARY) if f.endswith(".mp4")]
    except Exception:
        return []
    skip = {str(x) for x in (exclude_ids or set())}
    files = [p for p in files if os.path.basename(p)[7:-4] not in skip
             and not os.path.exists(os.path.join(output_dir, os.path.basename(p)))]
    files.sort(key=os.path.getmtime)  # oldest use first
    out = []
    os.makedirs(output_dir, exist_ok=True)
    for p in files[:num_clips]:
        try:
            dst = os.path.join(output_dir, os.path.basename(p))
            shutil.copy2(p, dst)
            os.utime(p, None)  # mark as just used
            out.append(dst)
        except Exception:
            pass
    if out:
        print(f"♻️  {len(out)} fight clips from the local library")
    return out


def fetch_pexels_videos(search_query: str, num_clips: int = 5, output_dir: str = "output/videos/clips", exclude_ids: set = None,
                        fallback: str | None = "wrestling ring", allow_reuse: bool = False,
                        fights_only: bool = False) -> list[str]:
    """
    Pexels API se stock video clips download karo.
    Clips used in any past video (or in exclude_ids) are skipped.
    Files are named pexels_<id>.mp4 so ids can be remembered after upload.
    fallback: search used once if this query has no fresh clips (None = no fallback).
    allow_reuse: when the search has run out of fresh clips, take the ones used
    longest ago (never ones already in this video) instead of returning nothing.
    fights_only: only fight clips; always reuses older fight clips (and the local
    fight library) rather than returning nothing.
    Returns: list of downloaded file paths
    """
    os.makedirs(output_dir, exist_ok=True)
    downloaded = []
    if fights_only:
        allow_reuse = True
    try:
        from brain.uniqueness import seen
        history = [str(x) for x in seen("clip_id")]  # oldest first
    except Exception:
        history = []
    this_video = {str(x) for x in (exclude_ids or set())}
    used_ids = set(history) | this_video

    headers = {"Authorization": PEXELS_API_KEY}

    try:
        params = {
            "query": search_query,
            "per_page": 40 if fights_only else min(max(num_clips * 3, 15), 40),
            "orientation": "landscape",
            "size": "medium",
            "page": 1,
        }

        # Clips from past videos are skipped, so walk through result pages until
        # there are enough fresh ones (searches are cached, see _search).
        videos, total = [], None
        while params["page"] <= (5 if fights_only else 4):
            data = _search(params, headers)
            if not data:
                break
            page_videos = data.get("videos", [])
            # fights_only: keep only clips whose page title shows actual fighting
            videos += [v for v in page_videos if is_fight_clip(v)] if fights_only else page_videos
            total = data.get("total_results", total)
            fresh = sum(1 for v in videos if str(v.get("id")) not in used_ids)
            if fresh >= num_clips or not page_videos or (total is not None and params["page"] * params["per_page"] >= total):
                break
            params["page"] += 1

        # Shuffle so every video picks a different subset, not always the same
        # top-of-the-search clips (the main cause of videos repeating clips)
        random.shuffle(videos)
        if allow_reuse:
            # Fresh clips first (shuffled), then the ones used longest ago
            age = {vid: k for k, vid in enumerate(history)}
            videos = [v for v in videos if str(v.get("id")) not in this_video]
            videos.sort(key=lambda v: age.get(str(v.get("id")), -1))
            used_ids = set(this_video)
        if not any(str(v.get("id")) not in used_ids for v in videos):
            if fallback:
                print(f"⚠️  Pexels: No fresh results for '{search_query}', trying '{fallback}'...")
                return fetch_pexels_videos(fallback, num_clips, output_dir, exclude_ids, fallback=None,
                                           fights_only=fights_only)
            print(f"⚠️  Pexels: No results for '{search_query}'")
            videos = []

        for i, video in enumerate(videos):
            vid_id = str(video.get("id", f"x{i}"))
            if vid_id in used_ids:
                continue
            if len(downloaded) >= num_clips:
                break
            filename = os.path.join(output_dir, f"pexels_{vid_id}.mp4")
            if os.path.exists(filename):
                continue

            # Already in the fight library: copy instead of downloading again
            lib = os.path.join(FIGHT_LIBRARY, f"pexels_{vid_id}.mp4")
            if fights_only and os.path.exists(lib):
                try:
                    shutil.copy2(lib, filename)
                    os.utime(lib, None)
                    downloaded.append(filename)
                    used_ids.add(vid_id)
                    continue
                except Exception:
                    pass

            # Best quality HD file prefer karo
            video_files = sorted(
                video.get("video_files", []),
                key=lambda x: x.get("width", 0),
                reverse=True,
            )

            # 1920 ya closest resolution lo (4K files are huge and get scaled down anyway)
            mp4s = [vf for vf in video_files if vf.get("file_type") == "video/mp4"]
            chosen = next((vf for vf in mp4s if 0 < vf.get("width", 0) <= 1920), mp4s[0] if mp4s else None)

            if not chosen:
                continue

            url = chosen["link"]

            try:
                dl = requests.get(url, timeout=60, stream=True)
                dl.raise_for_status()
                with open(filename, "wb") as f:
                    for chunk in dl.iter_content(chunk_size=8192):
                        f.write(chunk)

                if os.path.getsize(filename) > 10_000:  # at least 10KB
                    downloaded.append(filename)
                    used_ids.add(vid_id)
                    print(f"✅ Downloaded clip {len(downloaded)}: {filename}")
                    if fights_only:
                        _save_to_library(filename)
                else:
                    os.remove(filename)

            except Exception as e:
                print(f"⚠️  Clip {i} download failed: {e}")
                time.sleep(1)

    except Exception as e:
        print(f"❌ fetch_pexels_videos error: {e}")

    # Pexels empty or rate-limited: fight clips from earlier runs keep the video full of fights
    if fights_only and len(downloaded) < num_clips:
        downloaded += library_fight_clips(num_clips - len(downloaded), output_dir,
                                          this_video | {os.path.basename(p)[7:-4] for p in downloaded})
    print(f"✅ Total clips: {len(downloaded)} for '{search_query}'")
    return downloaded

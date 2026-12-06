# ============================================================
#   VIDEO_FETCHER.PY — Pexels se stock videos download karo
# ============================================================

import requests
import os
import time
import random
import re
from config import PEXELS_API_KEY

# Words in a Pexels video page slug (pexels.com/video/two-men-boxing-in-a-ring-123/)
# that prove the clip really shows fighting, not a gym, a crowd or a sunset
# Channel owner: WRESTLING and UFC/MMA fights only (no boxing, karate, sumo...)
FIGHT_WORDS = re.compile(
    r"wrestl|\bmma\b|\bufc\b|mixed-martial|grappl|takedown|jiu-jitsu|jujitsu|"
    r"octagon|cage-fight|submission|chokehold|body-slam|suplex")
NOT_FIGHT = re.compile(r"sumo|arm-wrestl|thumb-wrestl|box(ing|er)|"
                       r"(?<![a-z])(toys?|pupp(y|ies)|dogs?|cats?|kids?|child|children|cartoon)(?![a-z])")


def is_fight_clip(video: dict) -> bool:
    url = str(video.get("url", "")).lower()
    return bool(FIGHT_WORDS.search(url)) and not NOT_FIGHT.search(url)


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
    Returns: list of downloaded file paths
    """
    os.makedirs(output_dir, exist_ok=True)
    downloaded = []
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
            "per_page": min(max(num_clips * 3, 15), 40),  # extra: some fail, some were used before
            "orientation": "landscape",
            "size": "medium",
            "page": 1,
        }

        # Clips from past videos are skipped, so walk through result pages until
        # there are enough fresh ones. Page 1 first: a random deep page is often
        # empty for specific searches, which used to drop every video onto the
        # same generic fallback footage.
        videos, total = [], None
        while params["page"] <= (6 if fights_only else 4):
            response = requests.get(
                "https://api.pexels.com/videos/search",
                headers=headers,
                params=params,
                timeout=30,
            )
            response.raise_for_status()
            data = response.json()
            page_videos = data.get("videos", [])
            # fights_only: keep only clips whose page title shows actual fighting
            videos += [v for v in page_videos if is_fight_clip(v)] if fights_only else page_videos
            total = data.get("total_results", total)
            fresh = sum(1 for v in videos if str(v.get("id")) not in used_ids)
            if fresh >= num_clips or not page_videos or (total is not None and params["page"] * params["per_page"] >= total):
                break
            params["page"] += 1

        if allow_reuse:
            # Fresh clips first, then the ones used longest ago
            age = {vid: k for k, vid in enumerate(history)}
            videos = [v for v in videos if str(v.get("id")) not in this_video]
            videos.sort(key=lambda v: age.get(str(v.get("id")), -1))
            used_ids = set(this_video)
        if not any(str(v.get("id")) not in used_ids for v in videos):
            if fallback:
                print(f"⚠️  Pexels: No fresh results for '{search_query}', trying '{fallback}'...")
                return fetch_pexels_videos(fallback, num_clips, output_dir, exclude_ids, fallback=None,
                                           fights_only=fights_only)
            print(f"⚠️  Pexels: No fresh results for '{search_query}'")
            return []

        for i, video in enumerate(videos):
            vid_id = str(video.get("id", f"x{i}"))
            if vid_id in used_ids:
                continue
            if len(downloaded) >= num_clips:
                break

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
            filename = os.path.join(output_dir, f"pexels_{vid_id}.mp4")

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
                else:
                    os.remove(filename)

            except Exception as e:
                print(f"⚠️  Clip {i} download failed: {e}")
                time.sleep(1)

        print(f"✅ Total clips downloaded: {len(downloaded)}")
        return downloaded

    except requests.exceptions.RequestException as e:
        print(f"❌ Pexels API error: {e}")
        return []
    except Exception as e:
        print(f"❌ fetch_pexels_videos error: {e}")
        return []

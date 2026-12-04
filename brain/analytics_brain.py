# ============================================================
#   ANALYTICS_BRAIN.PY — Real trending topics + self-learning
#   Uses YouTube API to check real video performance
# ============================================================

import json
import os
import random
import requests
from datetime import datetime

BRAIN_FILE = os.path.expanduser("~/youtube_bot_data/brain_data.json")

# Base topics — rotated smartly
ALL_TOPICS = [
    "Pro Wrestling for New Fans - How the Business Actually Works",
    "The Greatest WrestleMania Moments of All Time",
    "How Wrestlers Train and Protect Each Other in the Ring",
    "The Monday Night Wars - Wrestling's Greatest Rivalry",
    "What Kayfabe Means and Why It Still Matters",
    "The Most Shocking Heel Turns in Wrestling History",
    "Royal Rumble - The Rules, Records and Legendary Performances",
    "The Attitude Era Explained - Wrestling's Wildest Years",
    "How AEW Changed the Wrestling Industry",
    "The Psychology of a Great Wrestling Match",
    "The Greatest Promos Ever Cut in Wrestling",
    "Steel Cage, Hell in a Cell and Ladder Matches - A History",
    "Famous Botches and the Recoveries That Saved the Match",
    "The Evolution of Women's Wrestling",
]

PALETTES = ["fire","ice","matrix","purple","gold","danger","cyber","royal","toxic","blood","ocean","sunset"]


def _load_brain() -> dict:
    if os.path.exists(BRAIN_FILE):
        try:
            with open(BRAIN_FILE) as f:
                return json.load(f)
        except Exception:
            pass
    return {
        "video_count": 0,
        "uploaded_videos": [],
        "topic_performance": {},
        "best_palette": None,
        "created_at": datetime.now().isoformat(),
    }


def _save_brain(data: dict):
    os.makedirs(os.path.dirname(BRAIN_FILE), exist_ok=True)
    with open(BRAIN_FILE, "w") as f:
        json.dump(data, f, indent=2)


def record_video(title: str, topic: str, video_id: str, title_style: str, palette: str, fmt: str = None):
    """Record video — self-learning starts here."""
    brain = _load_brain()
    brain["video_count"] = brain.get("video_count", 0) + 1

    brain.setdefault("uploaded_videos", []).append({
        "title": title,
        "topic": topic,
        "video_id": video_id,
        "palette": palette,
        "format": fmt,
        "uploaded_at": datetime.now().isoformat(),
        "views": 0,  # Will be updated by check_performance()
    })

    # Keep last 100
    brain["uploaded_videos"] = brain["uploaded_videos"][-100:]
    _save_brain(brain)
    print(f"🧠 Brain: Recorded video #{brain['video_count']} — {title[:50]}")


def check_and_learn(youtube_api_key: str = None):
    """Refresh real view counts from YouTube using the OAuth token (1 quota unit per 50 videos)."""
    brain = _load_brain()
    videos = [v for v in brain.get("uploaded_videos", []) if v.get("video_id")]
    if not videos:
        print("🧠 Brain: No videos to analyze yet")
        return
    try:
        import pickle
        from googleapiclient.discovery import build
        with open("youtube_token.pickle", "rb") as f:
            creds = pickle.load(f)
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        view_data = {}
        recent = videos[-50:]
        resp = yt.videos().list(part="statistics", id=",".join(v["video_id"] for v in recent)).execute()
        for item in resp.get("items", []):
            view_data[item["id"]] = int(item.get("statistics", {}).get("viewCount", 0))
        for v in brain["uploaded_videos"]:
            if v.get("video_id") in view_data:
                v["views"] = view_data[v["video_id"]]
        total = sum(view_data.values())
        print(f"🧠 Brain: refreshed {len(view_data)} videos, total views {total}")
        # Only learn a "best palette" when there is real signal, otherwise it is just noise
        if total >= 50:
            pv = {}
            for v in brain["uploaded_videos"]:
                if v.get("palette") and v.get("video_id") in view_data:
                    pv.setdefault(v["palette"], []).append(v.get("views", 0))
            avg = {k: sum(x) / len(x) for k, x in pv.items() if len(x) >= 3}
            if avg:
                brain["best_palette"] = max(avg, key=avg.get)
                print(f"🧠 Brain learned: Best palette = {brain['best_palette']}")
            # Learn how much of the channel should be current storylines vs
            # evergreen history, from what viewers actually watch
            news_views, ever_views, fmt_views = [], [], {}
            for v in brain["uploaded_videos"]:
                if v.get("video_id") not in view_data:
                    continue
                views = v.get("views", 0)
                if str(v.get("topic", "")).startswith("The Full Story"):
                    news_views.append(views)
                else:
                    ever_views.append(views)
                if v.get("format"):
                    fmt_views.setdefault(v["format"], []).append(views)
            if len(news_views) >= 5 and len(ever_views) >= 5:
                na = sum(news_views) / len(news_views)
                ea = sum(ever_views) / len(ever_views)
                if na + ea > 0:
                    brain["news_ratio"] = round(min(0.85, max(0.40, na / (na + ea))), 2)
                    print(f"🧠 Brain learned: storyline ratio = {brain['news_ratio']} "
                          f"(storyline avg {na:.0f} vs evergreen avg {ea:.0f} views)")
            favg = {k: sum(x) / len(x) for k, x in fmt_views.items() if len(x) >= 3}
            if favg:
                brain["best_format"] = max(favg, key=favg.get)
                print(f"🧠 Brain learned: Best format = {brain['best_format']}")
        else:
            brain["best_palette"] = None
        _save_brain(brain)
    except Exception as e:
        print(f"⚠️  Brain analytics failed: {e}")


def get_smart_topic() -> dict:
    """Pick a topic + video format combination that has never been made before."""
    from brain.trend_engine import TRENDING_TOPICS
    from brain.uniqueness import pick_angle, format_details

    brain = _load_brain()

    # Avoid last 30 used topics, and never repeat a topic+format pair
    recent_topics = [v.get("topic", "") for v in brain.get("uploaded_videos", [])[-30:]]
    pool = list(dict.fromkeys(list(ALL_TOPICS) + list(TRENDING_TOPICS)))

    # Superstar storyline mode: most videos retell the real, current
    # RAW / SmackDown / Dynamite stories (topics built from live headlines);
    # the rest rotate through evergreen wrestling history topics
    news_topics = []
    try:
        from news_fetcher import get_latest_wrestling_news
        news_topics = [f"The Full Story: {h}" for h in get_latest_wrestling_news(limit=6) if len(h) > 25]
    except Exception:
        pass
    # Fictional AI-universe episodes (SteelStorm Wrestling): our own characters,
    # AI-generated imagery, running storylines with continuity.
    # OFF by default: the channel owner wants a real WWE/AEW superstar in every
    # video. Set the UNIVERSE_RATIO env var (e.g. 0.3) to bring episodes back.
    universe_bd = None
    try:
        import os as _os
        if random.random() < float(_os.environ.get("UNIVERSE_RATIO", "0")):
            from brain import universe as uni
            universe_bd = uni.next_episode_brief()
    except Exception as ue:
        print(f"⚠️  Universe mode skipped: {ue}")

    if universe_bd:
        topic, fmt = pick_angle([universe_bd["topic"]], recent_topics)
    else:
        fresh_news = [t for t in news_topics if t not in recent_topics]
        # Storyline share starts at 65% and is re-learned from real view counts
        news_ratio = brain.get("news_ratio") or 0.65
        if fresh_news and random.random() < news_ratio:
            topic, fmt = pick_angle(fresh_news, recent_topics)
        else:
            topic, fmt = pick_angle(list(dict.fromkeys(news_topics + pool)), recent_topics)
    video_format = format_details(fmt)

    # Use best performing palette if we know it, else rotate
    best_palette = brain.get("best_palette")
    recent_palettes = [v.get("palette", "") for v in brain.get("uploaded_videos", [])[-4:]]
    available_palettes = [p for p in PALETTES if p not in recent_palettes]

    if best_palette and random.random() > 0.3:
        # 70% chance use best palette
        recommended_palette = best_palette
    elif available_palettes:
        recommended_palette = random.choice(available_palettes)
    else:
        recommended_palette = random.choice(PALETTES)

    video_num = brain.get("video_count", 0) + 1
    print(f"🧠 Brain: Video #{video_num} | Format: {video_format['name']} | Palette: {recommended_palette}")
    if best_palette:
        print(f"   Best performing palette so far: {best_palette}")

    return {
        "topic": topic,
        "recommended_palette": recommended_palette,
        "video_number": video_num,
        "format": video_format,
        "universe": universe_bd,
    }

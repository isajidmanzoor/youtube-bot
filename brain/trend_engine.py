# ============================================================
#   TREND ENGINE — Auto-detect trending pro wrestling topics
#   Honest, curiosity-driven titles (no invented results or
#   rumors-as-fact — fan commentary channel, not affiliated
#   with WWE, AEW or any promotion)
# ============================================================

import requests
import json
import random
import os
from datetime import datetime

# Fallback title templates — curiosity + clear value, no fake news or invented results
VIRAL_HOOKS = [
    "Pro Wrestling Explained in {minutes} Minutes (New Fan Guide)",
    "I Rewatched {num} Classic {promotion} Matches - Here Is What Holds Up",
    "{promotion} Storylines: How the Big Moments Really Come Together",
    "The {num} Moves That Changed Wrestling Forever",
    "How Wrestlers Actually Protect Each Other in the Ring",
    "Is {promotion} Better Than It Was {num} Years Ago? Honest Breakdown",
    "The Real Story Behind {show} Main Events",
    "{num} Wrestling Moments Fans Still Argue About",
    "Why Some Wrestling Finishes Age Badly - And Some Become Legendary",
    "Kayfabe Explained: What Wrestling Shows You and What It Hides",
    "The {num} Greatest {show} Matches Ranked",
    "How Wrestling Storylines Are Built - The {promotion} Way",
    "What Nobody Tells You About Life on the Wrestling Road",
    "{num} Famous Botches - And the Recoveries That Saved the Match",
    "The Art of the Heel Turn - Wrestling's Hardest Trick",
    "How {promotion} Builds a Main Event Star",
    "Wrestling's Most Dangerous Moves - Why You Rarely See Them Now",
    "From the Territory Days to {promotion}: How Wrestling Changed",
    "The {num} Best {show} Performances Ranked",
    "Why Wrestling Crowds Can Make or Break a Show",
]

TRENDING_TOPICS = [
    "The Greatest WrestleMania Main Events Ranked",
    "How Kayfabe Worked and Why It Broke",
    "The Monday Night Wars Explained for New Fans",
    "How Wrestlers Train to Take Bumps Safely",
    "The Rise of AEW and How It Changed the Industry",
    "The Attitude Era Explained - Why It Was So Popular",
    "How a Wrestling Match Is Called in the Ring",
    "The Most Shocking Heel Turns in Wrestling History",
    "Royal Rumble Records That May Never Be Broken",
    "How Championship Belts Are Made and Who Keeps Them",
    "The Psychology of a Great Wrestling Match",
    "Tag Team Wrestling - Why It Is an Art of Its Own",
    "The Greatest Promos in Wrestling History",
    "How Wrestling Referees Secretly Help Run the Match",
    "Steel Cage vs Hell in a Cell vs Ladder Matches Compared",
    "The History of the WrestleMania Streak",
    "How Wrestlers Protect Each Other During Dangerous Spots",
    "The Territory System - How Wrestling Worked Before Cable TV",
    "Why Wrestling Crowds Can Make or Break a Show",
    "The Greatest Underdog Stories in Wrestling",
    "How Entrance Music Became a Wrestling Superpower",
    "The Evolution of Women's Wrestling",
    "Botches and Recoveries - When Live Matches Go Wrong",
    "How Weekly Wrestling TV Is Produced Live",
    "The Hardest Working Champions in Wrestling History",
    "Why Some Wrestlers Become Legends and Others Never Do",
    "The Best Wrestling Matches of the Last Decade",
    "How Wrestling Storylines Are Planned Months in Advance",
    "The Most Famous Wrestling Families and Dynasties",
    "Japanese Strong Style vs American Sports Entertainment",
    "The Art of Selling - Wrestling's Most Underrated Skill",
    "Famous Wrestling Debuts That Shocked the Crowd",
    "How Pay Per View Changed Wrestling Forever",
    "The Greatest Rivalries in Wrestling History",
    "What Makes a Five Star Wrestling Match",
]

PROMOTIONS = ["WWE", "AEW", "NXT", "TNA", "NJPW", "Ring of Honor", "classic WWF", "WCW"]
SHOWS = ["RAW", "SmackDown", "AEW Dynamite", "WrestleMania", "SummerSlam", "Royal Rumble", "AEW All In", "Survivor Series"]
DAYS = ["7", "14", "3", "10", "21", "5"]
NUMS = ["5", "7", "10", "3", "8", "12", "6", "15"]
MINUTES = ["10", "15", "5", "20", "8", "12"]

INTROS = [
    "Hey guys welcome back! In the next few minutes we are breaking this down properly, including the parts most videos skip.",
    "What is up wrestling fans! Whether you grew up on classic WWF or found wrestling through AEW, this one is for you.",
    "Hey! Quick heads up before we start: wrestling is scripted entertainment, but the athleticism and the risks are completely real. Now let's get into it.",
    "Welcome back to the channel! A lot of people ask how this side of wrestling actually works. Today I am answering that honestly.",
    "What is going on guys! There is a ton of noise around this topic, so today we are cutting through it and looking at what actually happened.",
    "Hey everyone! I know there are a lot of clickbait wrestling channels out there. That is exactly why this video sticks to what we actually know.",
    "What is up! If you are new to wrestling and want to understand why millions of fans love it, this is the perfect place to start.",
    "Hey guys! By the end of this video you will see this match, this moment and this business in a completely different way.",
]

SECTION_HOOKS = [
    "But here is the part that most fans get wrong...",
    "Now this is the part that surprises most new fans...",
    "And this is where the story gets really wild...",
    "I want to stop here for a second because this detail matters...",
    "This next part is what separates casual viewers from diehard fans...",
    "Okay so here is the detail that a lot of videos leave out...",
    "Now pay close attention here because this is where everything changed...",
    "This is the twist that almost nobody saw coming...",
]

OUTROS = [
    "Alright guys that is everything! If you enjoyed this breakdown, drop your take in the comments - I read them all. Hit subscribe and I will see you at the next show. Peace!",
    "And there you have it. Remember: the outcomes are scripted, but the bumps, the injuries and the athleticism are very real - respect to everyone who steps in that ring. Like the video if it helped and subscribe for more. See you next time!",
    "That is all for today! Tell me in the comments which match, feud or moment I should break down next. Subscribe so you do not miss it, and I will catch you in the next one!",
    "So that is the full story. The comments are open - defend your favorite, argue your case, keep it respectful. Make sure you subscribe so you do not miss the next breakdown. See you there!",
]


def get_trending_topic():
    """Get a random trending topic."""
    return random.choice(TRENDING_TOPICS)


def _past_titles() -> list:
    """Every title this channel has published (uniqueness memory + brain history)."""
    from brain.uniqueness import seen
    titles = list(seen("title"))
    try:
        brain_file = os.path.expanduser("~/youtube_bot_data/brain_data.json")
        if os.path.exists(brain_file):
            with open(brain_file) as f:
                data = json.load(f)
            titles += [v.get("title", "") for v in data.get("uploaded_videos", [])]
    except Exception:
        pass
    return [t for t in dict.fromkeys(titles) if t]


def _title_is_fresh(title: str, past: list) -> bool:
    from brain.uniqueness import text_similarity, TITLE_SIMILARITY_LIMIT
    return bool(title) and all(text_similarity(title, old) < TITLE_SIMILARITY_LIMIT for old in past)


def generate_viral_title(topic: str = None, promotion: str = None, show: str = None, video_format: dict = None):
    """Generate a curiosity-driven title that matches the topic and never resembles a past title."""
    past = _past_titles()
    recent_str = "\n".join(f"- {t}" for t in past[-30:]) if past else "None"
    topic_hint = topic or random.choice(TRENDING_TOPICS)
    promotion = promotion or random.choice(PROMOTIONS)
    show = show or random.choice(SHOWS)
    format_hint = f'\nThe video format is "{video_format["name"]}": {video_format["structure"]}' if video_format else ""

    prompt = f"""You are a YouTube title expert for an honest pro wrestling fan channel (history, breakdowns, explainers).

Write 1 YouTube title for a video about: "{topic_hint}"{format_hint}

Rules:
- The title MUST accurately describe that exact topic and format (viewers leave fast if the title over-promises, which kills recommendations)
- Create a curiosity gap the video really answers: an unexpected contrast, a precise question, a hidden detail, or a surprising moment
- Use a different structure and different key words from ALL of these past titles:
{recent_str}
- NEVER invent match results, injuries, firings, returns or backstage news; never present a rumor as confirmed fact
- No fake urgency (no "breaking", "just announced", "leaked") unless the topic itself is about news
- Max 70 characters (longer titles get cut in search and suggested videos), no hashtags, no quotes, at most one ALL-CAPS word
- SEO: put the words people actually type into YouTube search (e.g. "WWE", "AEW", "wrestling", the show,
  match type or era name) in the first 40 characters; put the curiosity part after them
- Mention {promotion} or {show} only if it fits the topic
- Natural English a viewer would say out loud: do not paste the format's name into it or add bracketed labels like "(Last SHOCKS)"

Reply with ONLY the title, nothing else."""

    try:
        from config import GROQ_API_KEY, GROQ_MODEL
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        for attempt in range(3):
            payload = {
                "model": GROQ_MODEL, "reasoning_effort": "low",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 400,
                "temperature": 0.9 + attempt * 0.05
            }
            resp = requests.post("https://api.groq.com/openai/v1/chat/completions",
                               headers=headers, json=payload, timeout=15)
            if resp.status_code != 200:
                break
            title = resp.json()["choices"][0]["message"]["content"].strip()
            title = title.strip('"').strip("'").strip()
            if len(title) > 70:
                print(f"⚠️ AI title too long ({len(title)} chars), retrying: {title}")
                continue
            if len(title) > 10 and _title_is_fresh(title, past):
                print(f"✅ AI Title: {title}")
                return title
            print(f"⚠️ AI title too close to an old one, retrying: {title}")
    except Exception as e:
        print(f"⚠️ AI title failed, using template: {e}")

    # Topic itself (optionally with the format) is a safe, on-topic fallback
    candidates = [topic] if topic else []
    if topic and video_format:
        candidates.append(f"{topic}: {video_format['name']}")
    for c in candidates:
        if _title_is_fresh(c, past):
            return c

    title = candidates[-1] if candidates else None
    for _ in range(30):
        template = random.choice(VIRAL_HOOKS)
        candidate = template.format(
            days=random.choice(DAYS),
            num=random.choice(NUMS),
            minutes=random.choice(MINUTES),
            promotion=promotion,
            show=show,
        )
        if _title_is_fresh(candidate, past):
            return candidate
        title = title or candidate
    return title


def get_random_elements(topic: str = None, video_format: dict = None):
    """Get all random elements for a unique video. Title is generated for `topic`."""
    from brain.uniqueness import pick_fresh
    topic = topic or get_trending_topic()
    show = random.choice(SHOWS)
    promotion = random.choice(PROMOTIONS)
    return {
        "topic": topic,
        "title": generate_viral_title(topic, promotion=promotion, show=show, video_format=video_format),
        "format": video_format,
        "show": show,
        "promotion": promotion,
        "days": random.choice(DAYS),
        "num": random.choice(NUMS),
        # Style references only — the script writes its own fresh intro/outro
        "intro": pick_fresh("intro_style", INTROS),
        "section_hook": pick_fresh("section_hook", SECTION_HOOKS),
        "outro": pick_fresh("outro_style", OUTROS),
    }

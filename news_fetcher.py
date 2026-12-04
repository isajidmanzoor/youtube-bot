import requests
import re

def get_latest_wrestling_news(limit=3):
    """Fetch latest pro wrestling headlines from Google News RSS (free, no API key needed)."""
    try:
        resp = requests.get(
            "https://news.google.com/rss/search?q=WWE%20OR%20AEW%20wrestling&hl=en-US&gl=US&ceid=US:en",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        resp.raise_for_status()
        content = resp.text

        titles = re.findall(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", content)
        # First <title> is the feed's own name; drop it and anything non-headline
        titles = [t.strip() for t in titles[1:] if t.strip() and "Google News" not in t]
        # Google News appends " - Publisher" to each headline; drop it so titles read clean
        titles = [re.sub(r"\s+-\s+[^-]{2,40}$", "", t).strip() for t in titles]
        # Official sites add "| AEW | All Elite Wrestling News, Videos & Events | Official Website"
        import html as _html
        boiler = re.compile(r"^(aew|wwe|all elite wrestling.*|.*official website.*|.*news, videos.*)$", re.I)
        clean = []
        for t in titles:
            parts = [p.strip() for p in _html.unescape(t).split(" | ")]
            while len(parts) > 1 and boiler.match(parts[-1]):
                parts.pop()
            clean.append(" | ".join(parts))
        titles = clean[:limit]

        if titles:
            return titles
        return []
    except Exception as e:
        print(f"News fetch failed: {e}")
        return []

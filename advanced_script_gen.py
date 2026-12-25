# ============================================================
#   ADVANCED_SCRIPT_GEN.PY — AI Scene Director
#   Generates 700-900 word scripts with scene breakdown
# ============================================================

from __future__ import annotations

import requests
import json
import random
import re
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from brain.trend_engine import get_random_elements
from brain.uniqueness import seen, uniqueness_report, FORMATS, format_details

try:
    from config import GROQ_API_KEY, GROQ_MODEL
except ImportError:
    GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
    GROQ_MODEL = "openai/gpt-oss-120b"


DISCLAIMER = "Fan commentary channel. Not affiliated with WWE, AEW or any wrestling promotion."
MAX_ATTEMPTS = 3


def generate_advanced_script(topic: str = None, intelligence: dict | None = None, video_format: dict | None = None,
                             universe: dict | None = None):
    """Generate a complete 5+ minute curiosity-driven script that repeats nothing from past videos."""
    video_format = video_format or format_details(random.choice(FORMATS))
    # Title is generated for the chosen topic, so title and script always match
    e = get_random_elements(topic, video_format)

    intelligence_prompt = _format_intelligence_for_prompt(intelligence) if intelligence else ""

    universe_prompt = ""
    if universe:
        # Fictional-universe episode: our own promotion and canon replace the real ones
        try:
            from brain.universe import PROMOTION, WEEKLY_SHOW
            e["promotion"], e["show"] = PROMOTION, WEEKLY_SHOW
        except Exception:
            pass
        universe_prompt = f"""

FICTIONAL UNIVERSE MODE (this episode is OUR original fiction):
{universe.get('prompt_block', '')}
- The HONESTY RULES above protect REAL people; this roster is fictional and fully ours, so invent the match freely inside the booking rules.
- NEVER mention WWE, AEW, or any real wrestler or promotion anywhere in this video.
- "featured_superstar" is one of OUR roster names (the main-event wrestler tonight), never a real person.
- For 5-7 of the scenes, set "visual" to an AI image prompt that starts with exactly "AI: " and shows OUR named wrestlers at that moment (e.g. "AI: Kade Vortex diving off the top rope onto Rex Tempest"). The remaining scenes use normal stock searches ("arena crowd cheering", "stadium lights night").
"""

    # Add latest wrestling news for current, relevant content (not in fictional episodes)
    news_prompt = ""
    if not universe:
        try:
            from news_fetcher import get_latest_wrestling_news
            news = get_latest_wrestling_news(limit=3)
            if news:
                news_list = "\n".join(f"- {n}" for n in news)
                news_prompt = f"\n\nIMPORTANT: You may reference one of these real recent wrestling headlines naturally in your script (as context that the wrestling world is active right now). Present them as reported news, never add details that are not in the headline:\n{news_list}\n"
        except Exception:
            pass

    feedback = ""
    best = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        prompt = _build_prompt(e, video_format, intelligence_prompt, news_prompt + universe_prompt, feedback)
        data = _call_model(prompt, temperature=min(1.1, 0.92 + 0.08 * (attempt - 1)))
        if not data:
            break
        data = _finalize(data, e, video_format, intelligence, universe=universe)
        report = data["uniqueness"]
        if report["unique"]:
            return data
        print(f"⚠️ Draft {attempt} rejected: {'; '.join(report['problems'])}")
        if best is None or report["script_overlap"] < best["uniqueness"]["script_overlap"]:
            best = data
        feedback = ("\n\nYOUR PREVIOUS DRAFT WAS REJECTED: "
                    + "; ".join(report["problems"])
                    + ". Fix every point: write fresh wording where it repeated past videos, and make the "
                      "thumbnail text and the featured superstar match exactly what the script delivers.")

    # Caller blocks the upload if even the best draft still repeats past content
    if best:
        return _repair_thumbnail(best)
    return _repair_thumbnail(_finalize(_fallback(e, video_format, intelligence), e, video_format, intelligence, universe=universe))


def _build_prompt(e, video_format, intelligence_prompt, news_prompt, feedback):
    past_openings = "\n".join(f"- {o}" for o in seen("opening")[-15:]) or "- none yet"
    past_questions = "\n".join(f"- {q}" for q in seen("curiosity_question")[-15:]) or "- none yet"
    past_thumbs = ", ".join(seen("thumbnail_text")[-20:]) or "none yet"
    sections = "\n".join(f"{i}. {s}" for i, s in enumerate(video_format["sections"], 1))
    star_block = ""
    if "FICTIONAL UNIVERSE MODE" not in news_prompt:
        try:
            from star_photo import STAR_NAMES, recent_stars
            recent = ", ".join(recent_stars(6)) or "none yet"
            star_block = (
                "\n\nSUPERSTAR OF THIS VIDEO (every video centers on one real WWE/AEW superstar):\n"
                f"- Pick featured_superstar from this list (we have licensed photos of them): {', '.join(STAR_NAMES)}.\n"
                "- If the topic or headline names one of them, that is the pick. Otherwise pick the one most truly "
                "connected to the topic, and build the story around them (their matches, rivalries, moments) using only real, widely known facts.\n"
                f"- Recently featured, so prefer someone else unless the topic is about them: {recent}.\n")
        except Exception:
            pass
    news_prompt = news_prompt + star_block

    return f"""You are an elite YouTube scriptwriter for an honest pro wrestling fan channel (WWE, AEW, classic WWF, wrestling history and match breakdowns).
Create a DETAILED 5-minute video script (750-850 words) about: "{e['topic']}"

Use this EXACT title: "{e['title']}"

VIDEO FORMAT: {video_format['name']}
{video_format['structure']}
Sections, in order:
{sections}
Where it fits, use {e['promotion']} and {e['show']} as the concrete example.

LIVE FIGHT FEEL (make the viewer feel ringside - this is the channel's signature):
- When you describe a match or a key spot, call it PLAY-BY-PLAY in present tense like a ringside commentator: "He ducks the clothesline... SPEAR! One... two... kickout at two and the building explodes!"
- After every big beat, describe the crowd: the pop, the boos, the chants (factually for famous moments, generically otherwise).
- Short, punchy sentences during action. Slower, dramatic lines between fights. Build to the finish like a real broadcast.
- Write the booth like real partners: [COLOR] reacts to what [PBP] just called ("Did you SEE that?!", "I have been saying this for weeks!"), and [PBP] sets [COLOR] up with questions.

CURIOSITY ENGINE (this is what keeps people watching):
- Sentence 1 IS the hook: a precise, surprising question or contrast about the topic. No greeting, no "welcome back", no channel intro.
- Within the first 15 seconds, promise what the viewer will know by the end (the open loop).
- Every 45-60 seconds, close one small loop and open the next one ("but that is not the part that shocked the locker room...").
- Tease the strongest point early and reveal it late, right before the call to action.
- Every question you open MUST be answered inside this video. Never tease something the video does not deliver.
- Use concrete details, not vague hype. Short sentences. Talk to "you".
- Write like a passionate fan who respects the business: the drama, the athleticism, the storytelling.
- Section hook you may adapt: "{e['section_hook']}"
- Intro style reference (do NOT copy it): "{e['intro']}"
- Outro style reference (do NOT copy it): "{e['outro']}"
- The final lines invite the viewer to comment their take and subscribe.

NEVER REPEAT THE CHANNEL'S PAST VIDEOS:
Opening lines already used (do not reuse their wording or structure):
{past_openings}
Curiosity questions already used:
{past_questions}
Thumbnail texts already used: {past_thumbs}

HONESTY RULES (YouTube removes or buries channels that break these):
- When the topic covers a current storyline (RAW, SmackDown, Dynamite), tell it like a fight story - the feud, the attacks, the betrayals, the title stakes, what happened in the ring and on the mic - because wrestling storylines are public TV drama. Use ONLY the news context provided plus widely known events; add nothing beyond them.
- Wrestlers are real people. NEVER invent match results, injuries, contract news, firings, returns or backstage stories.
- Rumors must be labeled as rumors ("according to reports", "fans speculate"); never present speculation as confirmed fact.
- Widely known wrestling history (famous matches, famous moments, eras, match types, how the business works) is fine to explain.
- No hate, mockery of real injuries, or medical speculation about any wrestler.
- It is fine to acknowledge wrestling is scripted entertainment while respecting that the athleticism and risks are real.
- This is a fan commentary channel, not affiliated with any promotion; never speak as if you represent WWE or AEW.
{intelligence_prompt}{news_prompt}{feedback}

Return ONLY this exact JSON format:
{{
  "title": "{e['title']}",
  "curiosity_question": "the one question the hook opens and the ending answers",
  "payoff": "one sentence: the answer revealed at the end",
  "featured_superstar": "the ONE wrestler this video centers on, full ring name (e.g. Roman Reigns, Brock Lesnar, John Cena). EVERY video has one, even countdowns and history topics: pick the wrestler at the heart of it and talk about them by name several times in the script. Their face goes on the thumbnail",
  "thumbnail_text": "2-4 punchy words that LEAD with the featured superstar's name and state THIS video's real angle, matching the title and the payoff (title '5 Myths Busted' -> MOXLEY MYTHS BUSTED, not MOXLEY SHATTERS). Every word must be something the script actually says and shows: a viewer who clicks for the thumbnail must get exactly that",
  "script": "FULL SCRIPT HERE - 750-850 words, written as a TWO-MAN COMMENTARY BOOTH: every paragraph starts with [PBP] or [COLOR]. [PBP] is the lead play-by-play announcer (drives the story, calls the action, opens and closes the video). [COLOR] is the color commentator (reacts to what PBP just said, adds context, hot takes and humor, 1-3 sentences per turn). Open with [PBP], alternate naturally, roughly 65% PBP. The tags are never spoken: write them exactly as [PBP] or [COLOR] at the start of a paragraph only",
  "scenes": [
    {{"time": "0:00", "scene": "section name", "says": "the first 6-10 SPOKEN words of the script where this scene starts, copied exactly but WITHOUT the [PBP]/[COLOR] tags", "visual": "2-4 word stock footage search that SHOWS what is said in this scene", "text_overlay": "max 6 words, written for THIS video"}}
  ],
  "description_intro": "2 sentences; the FIRST sentence contains seo.primary_keyword word for word (it is shown in search results), both honest and specific to this video",
  "tags": ["12 tags: the exact search phrases a viewer would type for this video, from specific (show, era, match type) to broad (pro wrestling)"],
  "seo": {{
    "primary_keyword": "the single phrase people most type into YouTube for this video, 2-5 words, normally the featured superstar's name plus WWE/AEW, the show or the topic (e.g. 'Roman Reigns WrestleMania', 'Jon Moxley AEW title', 'Cody Rhodes SmackDown')",
    "secondary_keywords": ["6-8 related phrases people also search for this video, each 2-5 words, no repeats of the primary"],
    "hashtags": ["3 hashtags specific to THIS video, CamelCase, without the # sign"]
  }},
  "search_query": "2-4 word stock footage search for the main visual",
  "comment_question": "one specific question to ask viewers in the comments"
}}
Give 8-10 scenes: one or two per section, in order, with times spread across 0:00-5:00.
SCENES MUST MATCH THE VOICE: each "says" is copied word for word from the script, in script order,
and each "visual" is a concrete thing a camera can film at that moment, never an abstract idea,
and never the same visual twice. EVERY scene must be a WRESTLING or UFC/MMA fight search - two
people fighting - so the whole video feels like watching a live fight (e.g. "wrestlers grappling ring",
"wrestling takedown", "mma takedown cage", "wrestling match action", "ufc fight", "mma ground and pound").
No boxing, no crowds, arenas, gyms, scenery or people talking."""


def _call_model(prompt: str, temperature: float = 0.92):
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": GROQ_MODEL, "reasoning_effort": "low",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 4000,
        "temperature": temperature,
    }
    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"].strip()

        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()

        data = json.loads(content)
        if not data.get("script"):
            raise ValueError("empty script")
        return data
    except Exception as ex:
        print(f"❌ Script error: {ex}")
        return None


def _finalize(data, e, video_format, intelligence, universe=None):
    """Fill metadata (disclaimer always present) and run the uniqueness check."""
    data["title"] = e["title"]
    data["topic"] = e["topic"]
    data["format"] = video_format
    data["elements"] = e
    if intelligence:
        data["intelligence"] = _compact_intelligence(intelligence)

    script = data.get("script", "").strip()
    low = script.lower()
    if not any(t in low for t in ["never", "risk", "respect", "scripted", "trained", "careful"]):
        script += " And remember, these are trained professionals taking real risks - never try these moves at home."
    if "comment" not in script[-500:].lower():
        script += " Drop your take in the comments, and subscribe so you do not miss the next breakdown."
    # Winner's Picks: the partner store's spoken plug, just before the closing call to action
    import sponsor
    script = sponsor.inject(script, seed=e["title"])
    data["script"] = script

    scenes = [s for s in data.get("scenes", []) if isinstance(s, dict)]
    for s in scenes:
        s["text_overlay"] = str(s.get("text_overlay", "")).strip().upper()[:42]
    data["scenes"] = scenes

    # ── Per-video SEO pack (AI-chosen keywords, with safe fallbacks) ──
    seo = data.get("seo") if isinstance(data.get("seo"), dict) else {}
    primary = " ".join(str(seo.get("primary_keyword") or e["topic"]).split())[:60]
    secondary = [" ".join(str(s).split())[:50] for s in (seo.get("secondary_keywords") or []) if str(s).strip()][:8]
    vid_hashtags = ["".join(ch for ch in str(h) if ch.isalnum()) for h in (seo.get("hashtags") or []) if str(h).strip()]
    vid_hashtags = [h for h in vid_hashtags if h][:3]

    # WWE / AEW search pack: the real promotion and show this video is about,
    # worked out from its superstar and headline (never a random brand)
    ws, star = None, None
    if not universe:
        import wrestling_seo
        from star_photo import find_star
        star = find_star(str(data.get("featured_superstar", ""))) or find_star(e["title"]) or find_star(e["topic"])
        if star:
            last = star.split()[-1].lower()
            if len(re.findall(rf"(?<![a-z]){re.escape(last)}(?![a-z])", script.lower())) < 4:
                star = find_star(e["title"]) or find_star(e["topic"])  # only a star the video is really about
        ws = wrestling_seo.build(star, f"{e['title']} {e['topic']}")
        # An AEW video must not call itself WWE (and the other way round): fix the
        # title's promotion when it names the wrong one, e.g. an MJF video saying WWE
        _other = {"AEW": "WWE", "WWE": "AEW"}[ws["brand"]] if ws["brand"] in ("AEW", "WWE") else None
        if _other and re.search(rf"\b{_other}\b", data["title"]) and not re.search(rf"\b{ws['brand']}\b", data["title"]):
            data["title"] = re.sub(rf"\b{_other}\b", ws["brand"], data["title"])
        # The superstar's name is what fans search: lead the title with it when it fits
        if star and not find_star(data["title"]):
            longer = f"{star}: {data['title']}"
            if len(longer) <= 70:
                data["title"] = longer
        print(f"🔎 SEO: {ws['brand']}{' / ' + ws['show'] if ws['show'] else ''}"
              f"{' / ' + star if star else ''}")

    # The first ~150 characters show in search, so the keyword intro comes first
    intro = data.get("description_intro") or f"{primary}: {data['title']} - the full story, broken down."
    if primary.lower() not in intro.lower():
        intro = f"{primary} - {intro}"
    if star and star.lower() not in intro.lower():
        intro = f"{star} ({ws['brand']}): {intro}"
    seo_block = ("📌 IN THIS VIDEO\n" + "\n".join(f"• {s}" for s in secondary[:6]) + "\n\n") if secondary else ""

    if ws:
        # YouTube shows the first 3 hashtags above the title: star, promotion, show
        hash_pool = ws["hashtags"] + vid_hashtags + ["ProWrestling", "Wrestling"]
    else:
        hash_pool = vid_hashtags + ["WWE", "AEW", "Wrestling", "ProWrestling",
                                    e["promotion"].replace(" ", ""), e["show"].replace(" ", "")]
    seen_h, hashtags = set(), []
    for h in hash_pool:
        if h and h.lower() not in seen_h:
            hashtags.append(h); seen_h.add(h.lower())
    hashtag_line = " ".join(f"#{h}" for h in hashtags[:8])

    fiction_line = ""
    if universe:
        fiction_line = "🌌 This episode is ORIGINAL FICTION: every wrestler and storyline is an invented character from our AI universe, with AI-generated imagery.\n"
    timestamps = "\n".join(f"{s.get('time', '')} - {s.get('scene', '')}" for s in scenes if s.get("time"))
    data["description"] = (
        f"{intro}\n\n"
        + sponsor.description_block()
        + seo_block
        + (f"⏱️ TIMESTAMPS\n{timestamps}\n\n" if timestamps else "")
        + f"🤼 ABOUT THIS CHANNEL\nHonest wrestling breakdowns: history, storylines, match psychology and the real athleticism behind the show.\n{fiction_line}{DISCLAIMER}\n\n"
        "⚠️ Wrestling is performed by trained professionals. Never attempt these moves.\n\n"
        "🔔 Subscribe for wrestling breakdowns all week!\n\n"
        f"{hashtag_line}"
    )
    if universe:
        data["universe"] = True

    question = data.get("comment_question") or f"What part of {e['topic'].lower()} should I cover next?"
    data["comment"] = (f"{question} 👇\n\n🤼 {DISCLAIMER}\n"
                       "🔔 Subscribe for more honest wrestling breakdowns!" + sponsor.comment_line())

    # Tags: primary keyword first, then the model's search phrases, then channel staples
    if universe:
        tags = [primary] + [str(t) for t in data.get("tags", []) if t] + secondary
        tags += ["ai wrestling", "fictional wrestling universe", e["promotion"].lower(), "pro wrestling", e["topic"].lower()[:30]]
    else:
        # Superstar + show first (what fans type), then the AI's phrases, then the brand staples
        tags = [primary] + ws["tags"][:4] + [str(t) for t in data.get("tags", []) if t] + secondary + ws["tags"][4:]
    deduped, seen_t = [], set()
    for t in tags:
        k = " ".join(str(t).split()).lower()
        if k and k not in seen_t:
            deduped.append(" ".join(str(t).split())); seen_t.add(k)
    data["tags"] = deduped[:20]  # uploader's clean_tags keeps the total under YouTube's 500-char limit
    data["seo"] = {"primary_keyword": primary, "secondary_keywords": secondary, "hashtags": hashtags[:8]}
    if ws:
        data["seo"].update(brand=ws["brand"], show=ws["show"], star=star)
    data["search_query"] = data.get("search_query") or "wrestling ring fight"

    data["uniqueness"] = uniqueness_report(data)
    # Thumbnail promise must be what the video delivers: a mismatch sends the draft back
    mismatch = _thumbnail_mismatch(data)
    if mismatch:
        data["uniqueness"]["unique"] = False
        data["uniqueness"].setdefault("problems", []).extend(mismatch)
    word_count = len(script.split())
    print(f"✅ Script: {data['title']} | {video_format['name']}")
    print(f"   Words: {word_count} (~{word_count // 150} min read) | overlap with past: {data['uniqueness']['script_overlap']:.0%}")
    return data


_THUMB_STOP = {"the", "and", "for", "with", "this", "that", "what", "why", "how", "who", "was",
               "is", "are", "his", "her", "its", "of", "to", "in", "on", "at", "vs", "a", "an"}


def _stem(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())[:5]


def _thumbnail_mismatch(data) -> list:
    """Problems where the thumbnail promises something the script does not deliver."""
    problems = []
    script = re.sub(r"\[(PBP|COLOR)\]", " ", str(data.get("script", ""))).lower()
    script_stems = {_stem(w) for w in script.split()}
    thumb = str(data.get("thumbnail_text", ""))
    star = str(data.get("featured_superstar", "")).strip()
    if star:
        last = star.split()[-1].lower()
        mentions = len(re.findall(rf"(?<![a-z]){re.escape(last)}(?![a-z])", script))
        if mentions < 4:
            problems.append(f"the thumbnail features {star} but the script names them only {mentions} times; "
                            f"make {star} the center of the story (at least 4 mentions, opening and payoff)")
    missing = [w for w in re.findall(r"[A-Za-z0-9']+", thumb)
               if len(w) > 2 and w.lower() not in _THUMB_STOP and _stem(w) not in script_stems]
    if missing:
        problems.append(f"thumbnail words {', '.join(missing)} promise something the script never says; "
                        "every thumbnail claim must be shown in the video")
    return problems


def _safe_thumbnail(data) -> str:
    """Fallback thumbnail text built only from the star and the honest title."""
    star = str(data.get("featured_superstar", "")).strip()
    title = str(data.get("title", ""))
    angle = title.split(":", 1)[1] if ":" in title else title
    angle = " ".join(re.sub(r"[^\w#' ]", " ", angle).split()[:3])
    return (f"{star.split()[-1]} · {angle}" if star else angle).upper()


def _repair_thumbnail(data):
    """Retries ran out: make the thumbnail honest instead of failing the whole run.
    A star the script barely mentions is dropped (the photo picker then uses the
    most-mentioned star), and unsupported thumbnail words are replaced."""
    if not _thumbnail_mismatch(data):
        return data
    star = str(data.get("featured_superstar", "")).strip()
    if star:
        last = star.split()[-1].lower()
        body = str(data.get("script", "")).lower()
        if len(re.findall(rf"(?<![a-z]){re.escape(last)}(?![a-z])", body)) < 4:
            data["featured_superstar"] = ""
    if _thumbnail_mismatch(data):
        data["thumbnail_text"] = _safe_thumbnail(data)
        print(f"🩹 Thumbnail text rebuilt to match the video: {data['thumbnail_text']}")
    data["uniqueness"] = uniqueness_report(data)
    return data


def _format_intelligence_for_prompt(intelligence: dict) -> str:
    """Summarize the studio brief for the model without bloating the prompt."""
    viral = intelligence.get("viral_probability_ai", {})
    opportunity = intelligence.get("opportunity_scanner", {})
    truth = intelligence.get("truth_verification_engine", {})
    story = intelligence.get("story_architect", {}).get("beats", [])
    psychology = intelligence.get("psychology_engine", [])
    thumbnail = intelligence.get("thumbnail_laboratory", {}).get("best_thumbnail", {})
    seo = intelligence.get("seo_laboratory", {})

    beats = "; ".join(f"{b.get('beat')}: {b.get('line')}" for b in story[:6])
    emotions = "; ".join(
        f"{p.get('second')}s={p.get('viewer_state')} -> {p.get('rewrite_instruction')}"
        for p in psychology[:7]
    )

    return f"""

AI STUDIO INTELLIGENCE:
- Opportunity: {opportunity.get('best_angle', '')}
- Content gap: {opportunity.get('content_gap', '')}
- Viral probability: {viral.get('viral_probability', 'n/a')}%, expected CTR {viral.get('ctr', 'n/a')}%, retention {viral.get('retention', 'n/a')}%
- Story beats: {beats}
- Psychology timeline: {emotions}
- SEO primary keyword: {seo.get('primary_keyword', '')}
- Thumbnail concept: {thumbnail.get('concept', '')}
- Truth rules: {', '.join(truth.get('required_checks', []))}
"""


def _compact_intelligence(intelligence: dict) -> dict:
    return {
        "run_id": intelligence.get("run_id"),
        "trend_score": intelligence.get("viral_probability_ai", {}).get("trend_score"),
        "viral_probability": intelligence.get("viral_probability_ai", {}).get("viral_probability"),
        "quality_gate": intelligence.get("quality_gate"),
        "best_thumbnail": intelligence.get("thumbnail_laboratory", {}).get("best_thumbnail"),
        "research_consensus": intelligence.get("research_swarm", {}).get("consensus"),
    }


def _fallback(e, video_format: dict | None = None, intelligence: dict | None = None):
    question = f"What actually decides whether {e['topic'].lower()} becomes legendary, or gets forgotten?"
    script = f"""{question} Stay with me, because the answer is not the one most fans expect, and I will give it to you before the end.

{e['intro']}

Today we are diving deep into {e['topic']}. I will keep it honest, and I will give the wrestlers the respect they deserve.

First, let me set the stage. Professional wrestling is scripted entertainment, but calling it fake misses the whole point. The outcomes are planned, yet the bodies flying through the air are real, the steel steps are real, and the twenty foot falls are real. Wrestlers are stunt performers, actors and elite athletes at the same time, often working three hundred days a year.

{e['section_hook']}

Think about what happens inside a single match in {e['promotion']}. Two performers are telling a story in real time, in one take, in front of thousands of live fans. They are protecting each other on every move while making it look like they are trying to tear each other apart. One mistimed step and someone can get seriously hurt. That trust between opponents is the most underrated skill in all of sports entertainment.

Now look at how the crowd changes everything. The same match in a silent arena and in a red hot arena feels like two different matches. Great wrestlers listen to the crowd and change the match on the fly. They slow down when fans need to breathe, and they explode exactly when the building is ready to erupt. That is why live shows like {e['show']} can swing so wildly from week to week.

Here is the part most people never think about. Behind every big moment there are weeks of planning. Storylines are pitched, rewritten and sometimes thrown out an hour before the show. Injuries change plans overnight. A performer who connects with the crowd can be pushed to the main event, while a cold storyline quietly disappears. Wrestling is live television with no second takes.

And this is where the business side gets interesting. Promotions compete for talent, for TV deals and for your attention. Eras rise and fall. What never changes is the simple formula: a hero you believe in, a villain you love to hate, and a payoff that feels earned. When those three click, wrestling produces moments that fans remember for the rest of their lives.

Here is the reality check. Not every match is a classic, not every storyline lands, and wrestlers pay a real physical price for our entertainment. Respecting that is part of being a real fan. Never try these moves at home, ever. These are trained professionals working in a controlled environment, and even they get hurt.

So, back to the question from the start. What decides the outcome is not the move set or the championship. It is the story the match tells and whether the crowd believes it. That is the whole secret of professional wrestling.

{e['outro']}"""

    # "says" anchors each scene to the narration, so its footage appears when it is spoken
    base_scenes = [
        {"time": "0:00", "scene": "Hook", "says": question, "visual": "wrestling ring spotlight", "text_overlay": "THE REAL STORY"},
        {"time": "0:30", "scene": "WhyNow", "says": "Today we are diving deep into", "visual": "arena crowd cheering", "text_overlay": "FULL BREAKDOWN"},
        {"time": "1:00", "scene": "Education", "says": "First, let me set the stage", "visual": "wrestlers grappling ring", "text_overlay": "REAL ATHLETES"},
        {"time": "1:45", "scene": "InsideTheMatch", "says": "Think about what happens inside a single match", "visual": "boxer training heavy bag", "text_overlay": "INSIDE THE RING"},
        {"time": "2:30", "scene": "TheCrowd", "says": "Now look at how the crowd changes everything", "visual": "stadium lights crowd night", "text_overlay": "THE CROWD"},
        {"time": "3:00", "scene": "BehindTheScenes", "says": "Here is the part most people never think about", "visual": "backstage corridor arena", "text_overlay": "BEHIND THE SCENES"},
        {"time": "3:45", "scene": "TheBusiness", "says": "And this is where the business side gets interesting", "visual": "muscular athlete gym training", "text_overlay": "THE BUSINESS"},
        {"time": "4:15", "scene": "RealityCheck", "says": "Here is the reality check", "visual": "athlete taped fists closeup", "text_overlay": "RESPECT THE RISK"},
        {"time": "4:45", "scene": "CTA", "says": "So, back to the question from the start", "visual": "referee boxing ring", "text_overlay": "COMMENT YOUR TAKE"},
    ]
    # Format sections replace the generic hook/why-now/basics/tips/reality labels,
    # keeping 9 scenes (the quality gate counts scenes)
    sections = (video_format or {}).get("sections") or []
    scenes = [dict(s) for s in base_scenes]
    for slot, section in zip([0, 1, 2, 5, 7], sections):
        scenes[slot].update({"scene": section, "text_overlay": section.upper()[:42]})

    return {
        "title": e["title"],
        "curiosity_question": question,
        "thumbnail_text": f"{(video_format or {}).get('name', 'The real answer').split(' (')[0]}",
        "script": script,
        "scenes": scenes,
        "description": f"{e['topic']} - broken down honestly.\n\n{DISCLAIMER}\n\n⚠️ Wrestling is performed by trained professionals. Never attempt these moves.\n\n#WWE #AEW #Wrestling #ProWrestling",
        "tags": ["pro wrestling", "wrestling history", "wwe", "aew", e["topic"].lower()[:30]],
        "seo": {"primary_keyword": e["topic"][:60],
                "secondary_keywords": ["pro wrestling explained", "wrestling history", f"{e['promotion']} storylines",
                                        "best wrestling moments", "wrestling match breakdown"],
                "hashtags": ["WrestlingBreakdown"]},
        "search_query": "wrestling ring fight",
        "comment": f"Which match or moment should I break down next? 👇\n\n🤼 {DISCLAIMER}\n🔔 Subscribe for more honest wrestling breakdowns!",
        "topic": e["topic"],
        "elements": e,
        "intelligence": _compact_intelligence(intelligence) if intelligence else None,
    }

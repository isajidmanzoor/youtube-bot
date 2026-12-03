# ============================================================
#   ADVANCED_VOICE_GEN.PY — Natural voice with pauses
# ============================================================

import os
import random
from gtts import gTTS
from config import AUDIO_DIR

# Speed variations for natural feel
SPEEDS = [False, False, False, True]  # 75% normal, 25% slow


def _add_natural_pauses(script: str) -> str:
    """Add natural pauses to make speech sound more human."""
    # Add pause after sentences
    script = script.replace(". ", "... ")
    script = script.replace("! ", "!... ")
    script = script.replace("? ", "?... ")

    # Add pause after section keywords
    keywords = [
        "Step one", "Step two", "Step three", "Step four",
        "First", "Second", "Third", "Finally",
        "Now", "Remember", "Important", "Warning",
        "Pro tip", "The key is", "Here is the secret",
    ]
    for kw in keywords:
        script = script.replace(kw, f"... {kw}")

    return script


# Edge TTS voices — much more natural than macOS say
MALE_VOICES_EDGE = [
    ("en-US-AndrewNeural", "+10%", "+0Hz"),
    ("en-US-GuyNeural", "+5%", "+2Hz"),
    ("en-US-BrianNeural", "+0%", "+0Hz"),
    ("en-US-ChristopherNeural", "-5%", "-2Hz"),
    ("en-GB-RyanNeural", "+8%", "+0Hz"),
    ("en-AU-WilliamMultilingualNeural", "+5%", "+0Hz"),
]
FEMALE_VOICES_EDGE = [
    ("en-US-AvaNeural", "+10%", "+2Hz"),
    ("en-US-EmmaNeural", "+5%", "+0Hz"),
    ("en-US-AriaNeural", "+8%", "+0Hz"),
    ("en-GB-SoniaNeural", "+5%", "-2Hz"),
    ("en-AU-NatashaNeural", "+0%", "+0Hz"),
]
# Fallback macOS voices
MALE_VOICES = ["Daniel", "Fred"]
FEMALE_VOICES = ["Samantha", "Karen"]

def generate_advanced_voiceover(script: str, filename: str, voice_profile: dict = None, gender: str = None) -> str | None:
    """
    Generate voiceover with natural variations using macOS 'say' for gender control.
    Returns: output file path or None
    """
    import subprocess, shutil
    os.makedirs(AUDIO_DIR, exist_ok=True)
    output_path = os.path.join(AUDIO_DIR, f"{filename}.mp3")

    if gender:
        clean_for_say = script.replace("*", "").replace("#", "").replace("_", "")
        clean_for_say = clean_for_say.replace("👉", "").replace("✅", "").replace("🔥", "")
        clean_for_say = clean_for_say.replace("💰", "").replace("🚀", "").replace("⚡", "")
        import re as _re
        clean_for_say = _re.sub(r"\[[^\]]*\]", " ", clean_for_say)
        clean_for_say = _re.sub(r"\(\s*\d{1,2}:\d{2}[^)]*\)", " ", clean_for_say)
        clean_for_say = _re.sub(r"(?i)\b(hook|scene|cta|outro|intro|narrator|voice-?over)\s*:\s*", " ", clean_for_say)
        clean_for_say = " ".join(clean_for_say.split())
        # Try Edge TTS first (much more natural)
        voice_pool = MALE_VOICES_EDGE if gender == "male" else FEMALE_VOICES_EDGE
        voice_name, rate, pitch = random.choice(voice_pool)
        try:
            import asyncio
            import edge_tts
            async def _edge_generate():
                import inspect, json
                kwargs = {"rate": rate, "pitch": pitch}
                if "boundary" in inspect.signature(edge_tts.Communicate).parameters:
                    kwargs["boundary"] = "WordBoundary"
                communicate = edge_tts.Communicate(clean_for_say, voice_name, **kwargs)
                if not hasattr(communicate, "stream"):
                    await communicate.save(output_path)
                    return
                # Keep word timings so the video can show what is being said
                words = []
                with open(output_path, "wb") as audio_file:
                    async for chunk in communicate.stream():
                        if chunk["type"] == "audio":
                            audio_file.write(chunk["data"])
                        elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                            start = chunk["offset"] / 1e7
                            parts = str(chunk.get("text", "")).split() or [""]
                            step = chunk.get("duration", 0) / 1e7 / len(parts)
                            words += [[round(start + k * step, 3), w] for k, w in enumerate(parts)]
                if words:
                    with open(output_path + ".words.json", "w") as f:
                        json.dump(words, f)
            if os.path.exists(output_path + ".words.json"):
                os.remove(output_path + ".words.json")
            asyncio.run(_edge_generate())
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                size_kb = os.path.getsize(output_path) / 1024
                print(f"✅ Voice (Edge TTS): {output_path} ({size_kb:.0f}KB, voice={voice_name}, rate={rate})")
                return output_path
        except Exception as e:
            print(f"⚠️ Edge TTS failed, falling back to macOS say: {e}")
            # Fallback to macOS say
            voice_name_say = random.choice(MALE_VOICES if gender == "male" else FEMALE_VOICES)
            aiff_path = output_path.replace(".mp3", ".aiff")
            try:
                subprocess.run(["say", "-v", voice_name_say, "-o", aiff_path, clean_for_say], check=True, timeout=600)
                subprocess.run(["ffmpeg", "-y", "-i", aiff_path, output_path], check=True, capture_output=True)
                os.remove(aiff_path)
                if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                    size_kb = os.path.getsize(output_path) / 1024
                    print(f"✅ Voice (say fallback): {output_path} ({size_kb:.0f}KB, voice={voice_name_say})")
                    return output_path
            except Exception as e2:
                print(f"⚠️ macOS say also failed: {e2}")

    # Clean script
    clean = script.replace("*", "").replace("#", "").replace("_", "")
    clean = clean.replace("👉", "").replace("✅", "").replace("🔥", "")
    clean = clean.replace("💰", "").replace("🚀", "").replace("⚡", "")
    clean = " ".join(clean.split())

    # Add natural pauses
    clean = _add_natural_pauses(clean)

    accents = [
        ("en", "com"),
        ("en", "co.uk"),
        ("en", "com.au"),
        ("en", "co.in"),
    ]
    if voice_profile:
        lang = "en"
        tld = voice_profile.get("tld", "com")
        slow = bool(voice_profile.get("slow", False))
    else:
        lang, tld = random.choice(accents)
        slow = random.choice(SPEEDS)

    try:
        tts = gTTS(text=clean, lang=lang, tld=tld, slow=slow)
        tts.save(output_path)

        if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
            size_kb = os.path.getsize(output_path) / 1024
            style = voice_profile.get("style", "auto") if voice_profile else "auto"
            print(f"✅ Voice: {output_path} ({size_kb:.0f}KB, style={style}, accent={tld})")
            return output_path
        return None

    except Exception as e:
        print(f"⚠️  Accent {tld} failed, trying default: {e}")
        try:
            tts = gTTS(text=clean, lang="en", slow=False)
            tts.save(output_path)
            if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
                print(f"✅ Voice (fallback): {output_path}")
                return output_path
        except Exception as e2:
            print(f"❌ Voice gen failed: {e2}")
        return None


# ── Two-man commentary booth ─────────────────────────────────
# (play-by-play voice, color commentator voice) — contrast in energy and accent
BOOTH_PAIRS = [
    (("en-US-AndrewNeural", "+12%", "+2Hz"), ("en-US-GuyNeural", "+2%", "-2Hz")),
    (("en-US-BrianNeural", "+10%", "+0Hz"), ("en-GB-RyanNeural", "+2%", "-2Hz")),
    (("en-US-ChristopherNeural", "+10%", "-2Hz"), ("en-AU-WilliamMultilingualNeural", "+3%", "+0Hz")),
    (("en-US-AndrewNeural", "+12%", "+0Hz"), ("en-US-AriaNeural", "+4%", "+0Hz")),
    (("en-US-GuyNeural", "+10%", "+0Hz"), ("en-US-EmmaNeural", "+3%", "+0Hz")),
]


def _clean_spoken(text: str) -> str:
    """Strip markup, emoji, tags and stage directions from text meant to be spoken."""
    import re as _re
    clean = text.replace("*", "").replace("#", "").replace("_", "")
    for em in ("👉", "✅", "🔥", "💰", "🚀", "⚡", "🤼", "👇", "🔔"):
        clean = clean.replace(em, "")
    clean = _re.sub(r"\[[^\]]*\]", " ", clean)
    clean = _re.sub(r"\(\s*\d{1,2}:\d{2}[^)]*\)", " ", clean)
    clean = _re.sub(r"(?i)\b(hook|scene|cta|outro|intro|narrator|voice-?over)\s*:\s*", " ", clean)
    return " ".join(clean.split())


def generate_commentary_booth(script: str, filename: str) -> str | None:
    """Two-voice broadcast booth from a script whose paragraphs start with [PBP] or [COLOR].

    Each speaker turn is synthesized with its own Edge TTS voice, the turns are
    concatenated, and the word timings are merged (shifted by each turn's start)
    so scene sync still knows when every word is spoken.
    Returns the mp3 path, or None so the caller falls back to a single voice.
    """
    import re as _re
    import json as _json
    try:
        import asyncio
        import edge_tts
        import inspect
    except Exception as e:
        print(f"⚠️ Booth unavailable (edge_tts missing): {e}")
        return None

    parts = _re.split(r"\[(PBP|COLOR)\]", script)
    turns = []
    lead = parts[0].strip()
    if lead:
        turns.append(("PBP", lead))
    for tag, text in zip(parts[1::2], parts[2::2]):
        text = text.strip()
        if text:
            turns.append((tag, text))
    if len(turns) < 4 or sum(1 for t, _ in turns if t == "COLOR") < 2:
        return None  # not a real two-man script

    pbp_voice, color_voice = random.choice(BOOTH_PAIRS)
    os.makedirs(AUDIO_DIR, exist_ok=True)
    output_path = os.path.join(AUDIO_DIR, f"{filename}.mp3")
    seg_paths, all_words, offset = [], [], 0.0

    supports_boundary = "boundary" in inspect.signature(edge_tts.Communicate).parameters

    async def _gen(text, voice, path):
        name, rate, pitch = voice
        kwargs = {"rate": rate, "pitch": pitch}
        if supports_boundary:
            kwargs["boundary"] = "WordBoundary"
        communicate = edge_tts.Communicate(text, name, **kwargs)
        words = []
        if not hasattr(communicate, "stream"):
            await communicate.save(path)
            return words
        with open(path, "wb") as f:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] in ("WordBoundary", "SentenceBoundary"):
                    start = chunk["offset"] / 1e7
                    ws = str(chunk.get("text", "")).split() or [""]
                    step = chunk.get("duration", 0) / 1e7 / len(ws)
                    words += [[round(start + k * step, 3), w] for k, w in enumerate(ws)]
        return words

    try:
        for i, (tag, text) in enumerate(turns):
            spoken = _clean_spoken(text)
            if not spoken:
                continue
            seg = os.path.join(AUDIO_DIR, f"{filename}_seg{i}.mp3")
            words = asyncio.run(_gen(spoken, pbp_voice if tag == "PBP" else color_voice, seg))
            if not (os.path.exists(seg) and os.path.getsize(seg) > 500):
                raise RuntimeError(f"segment {i} came back empty")
            dur = get_audio_duration(seg)
            all_words += [[round(offset + t, 3), w] for t, w in words]
            offset += dur
            seg_paths.append(seg)

        if len(seg_paths) < 4:
            raise RuntimeError("too few spoken segments")

        from moviepy.editor import AudioFileClip, concatenate_audioclips
        clips = [AudioFileClip(p) for p in seg_paths]
        combined = concatenate_audioclips(clips)
        combined.write_audiofile(output_path, fps=44100, logger=None)
        for c in clips:
            c.close()

        if not (os.path.exists(output_path) and os.path.getsize(output_path) > 10000):
            raise RuntimeError("combined audio too small")
        if all_words:
            with open(output_path + ".words.json", "w") as f:
                _json.dump(all_words, f)
        print(f"✅ Voice (booth): {output_path} ({os.path.getsize(output_path)//1024}KB, "
              f"{len(seg_paths)} turns, PBP={pbp_voice[0]}, COLOR={color_voice[0]})")
        return output_path
    except Exception as e:
        print(f"⚠️ Booth failed, falling back to single voice: {e}")
        return None
    finally:
        for p in seg_paths:
            try:
                os.remove(p)
            except Exception:
                pass


def get_audio_duration(audio_path: str) -> float:
    """Get audio duration in seconds."""
    try:
        from moviepy.editor import AudioFileClip
        clip = AudioFileClip(audio_path)
        duration = clip.duration
        clip.close()
        return duration
    except Exception:
        return 60.0

# ============================================================
#   MUSIC_GEN.PY — Real royalty-free background music
#   Downloads actual music from Free Music Archive
# ============================================================

import os
import random
import requests

MUSIC_DIR = "output/music"

# Real royalty-free music URLs (CC0 license - no copyright)
MUSIC_TRACKS = {
    "energetic": [
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-3.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-6.mp3",
    ],
    "exciting": [
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-8.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-11.mp3",
    ],
    "motivational": [
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-4.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-7.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-13.mp3",
    ],
    "trustworthy": [
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-5.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-9.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-14.mp3",
    ],
    "mysterious": [
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-10.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-12.mp3",
        "https://www.soundhelix.com/examples/mp3/SoundHelix-Song-16.mp3",
    ],
}


def generate_background_music(duration: float, mood: str = None, filename: str = "bg_music") -> str | None:
    """Download real royalty-free music for background."""
    if not mood:
        mood = random.choice(list(MUSIC_TRACKS.keys()))

    os.makedirs(MUSIC_DIR, exist_ok=True)
    output_path = os.path.join(MUSIC_DIR, f"{filename}.mp3")

    urls = MUSIC_TRACKS.get(mood, MUSIC_TRACKS["energetic"])
    url = random.choice(urls)

    try:
        print(f"🎵 Downloading music: mood={mood}")
        response = requests.get(url, timeout=30, stream=True)
        response.raise_for_status()

        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        if os.path.exists(output_path) and os.path.getsize(output_path) > 10000:
            print(f"✅ Music downloaded: {output_path} ({os.path.getsize(output_path)//1024}KB)")
            return output_path
        else:
            print("⚠️  Music download too small")
            return None

    except Exception as e:
        print(f"⚠️  Music download failed: {e}")
        return None


def generate_crowd_ambience(duration: float, filename: str = "crowd") -> str | None:
    """Synthesize an arena-crowd noise bed (no download needed).

    Shaped noise with slow swells and a few surge peaks reads as a distant
    arena roar once mixed at low volume under voice and music.
    """
    try:
        import wave
        import numpy as np

        sr = 22050
        n = int(max(5.0, duration) * sr)
        rng = np.random.default_rng()

        white = rng.standard_normal(n)
        brown = np.cumsum(white)
        brown -= brown.mean()
        brown /= (np.abs(brown).max() + 1e-9)

        # Remove the deep rumble, soften the highs: a distant-roar band
        rumble = np.convolve(brown, np.ones(400) / 400, mode="same")
        crowd = brown - rumble
        crowd = np.convolve(crowd, np.ones(8) / 8, mode="same")

        # Slow breathing swells + a few bigger surges (like pops after a spot)
        t = np.arange(n) / sr
        env = 0.6 + 0.25 * np.sin(2 * np.pi * t / 23.0) + 0.15 * np.sin(2 * np.pi * t / 7.3 + 1.7)
        for _ in range(max(2, int(duration / 45))):
            center = rng.uniform(10, max(12.0, duration - 5))
            width = rng.uniform(2.5, 5.0)
            env = env + 0.9 * np.exp(-0.5 * ((t - center) / width) ** 2)
        crowd *= env
        crowd /= (np.abs(crowd).max() + 1e-9)

        os.makedirs(MUSIC_DIR, exist_ok=True)
        path = os.path.join(MUSIC_DIR, f"{filename}.wav")
        data16 = (crowd * 32767 * 0.9).astype(np.int16)
        with wave.open(path, "w") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(data16.tobytes())
        print(f"✅ Crowd ambience: {path} ({os.path.getsize(path)//1024}KB)")
        return path
    except Exception as e:
        print(f"⚠️  Crowd ambience failed: {e}")
        return None


def generate_bell_intro(filename: str = "bell") -> str | None:
    """Ring announcer's bell: three decaying strikes - the signature fight-night opener."""
    try:
        import wave
        import numpy as np

        sr = 22050

        def strike(freq=940.0, dur=0.9):
            t = np.arange(int(sr * dur)) / sr
            tone = (np.sin(2 * np.pi * freq * t)
                    + 0.6 * np.sin(2 * np.pi * freq * 2.02 * t)
                    + 0.3 * np.sin(2 * np.pi * freq * 2.96 * t))
            return tone * np.exp(-5.0 * t)

        gap = np.zeros(int(sr * 0.28))
        s = strike()
        audio = np.concatenate([s, gap, s, gap, strike(dur=1.4)])
        audio /= (np.abs(audio).max() + 1e-9)

        os.makedirs(MUSIC_DIR, exist_ok=True)
        path = os.path.join(MUSIC_DIR, f"{filename}.wav")
        with wave.open(path, "w") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes((audio * 32767 * 0.9).astype(np.int16).tobytes())
        return path
    except Exception as e:
        print(f"⚠️  Bell intro failed: {e}")
        return None


def overlay_sound(base_path: str, sfx_path: str, output_path: str, sfx_volume: float = 0.5, at: float = 0.0) -> str | None:
    """Lay a short sound effect over the base audio at `at` seconds (no looping)."""
    try:
        from moviepy.editor import AudioFileClip, CompositeAudioClip

        base = AudioFileClip(base_path)
        sfx = AudioFileClip(sfx_path).volumex(sfx_volume).set_start(at)
        mixed = CompositeAudioClip([base, sfx]).set_duration(base.duration)
        mixed.write_audiofile(output_path, fps=44100, logger=None)
        base.close()
        sfx.close()
        return output_path
    except Exception as e:
        print(f"⚠️  SFX overlay failed: {e}")
        return None


def mix_audio_with_music(voice_path: str, music_path: str, output_path: str, music_volume: float = 0.07) -> str | None:
    """Mix voiceover with background music at low volume."""
    try:
        from moviepy.editor import AudioFileClip, CompositeAudioClip

        voice = AudioFileClip(voice_path)
        music = AudioFileClip(music_path)

        # Loop or trim music to match voice duration
        if music.duration < voice.duration:
            loops = int(voice.duration / music.duration) + 1
            from moviepy.editor import concatenate_audioclips
            music = concatenate_audioclips([music] * loops).subclip(0, voice.duration)
        else:
            music = music.subclip(0, voice.duration)

        music = music.volumex(music_volume)
        mixed = CompositeAudioClip([voice, music])
        mixed.write_audiofile(output_path, fps=44100, logger=None)

        voice.close()
        music.close()

        print(f"✅ Audio mixed with music: {output_path}")
        return output_path

    except Exception as e:
        print(f"⚠️  Mix failed (using voice only): {e}")
        return voice_path

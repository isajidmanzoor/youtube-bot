# ============================================================
#   ADVANCED_VIDEO_GEN.PY — Real zoom effects + transitions
#   Scene-based editing with actual zoom and fade effects
# ============================================================

import os
import math
import random
from moviepy.editor import (
    VideoFileClip, AudioFileClip, ColorClip,
    concatenate_videoclips, CompositeVideoClip, TextClip,
)
from config import VIDEO_WIDTH, VIDEO_HEIGHT, FPS, VIDEOS_DIR



def _resize_fill(clip, w, h):
    """Resize clip to fill frame exactly."""
    clip_ratio = clip.w / clip.h
    target_ratio = w / h
    if clip_ratio > target_ratio:
        new_h = h
        new_w = int(clip.w * h / clip.h)
    else:
        new_w = w
        new_h = int(clip.h * w / clip.w)
    clip = clip.resize((new_w, new_h))
    x = (new_w - w) // 2
    y = (new_h - h) // 2
    return clip.crop(x1=x, y1=y, x2=x + w, y2=y + h)


def _apply_zoom_effect(clip, zoom_type="in"):
    """Apply real zoom in or zoom out effect."""
    try:
        duration = clip.duration
        w, h = VIDEO_WIDTH, VIDEO_HEIGHT

        if zoom_type == "in":
            def zoom_in(t):
                scale = 1 + 0.05 * (t / duration)  # 1.0 to 1.05
                new_w = int(w * scale)
                new_h = int(h * scale)
                x = (new_w - w) // 2
                y = (new_h - h) // 2
                return clip.resize((new_w, new_h)).crop(x1=x, y1=y, x2=x+w, y2=y+h).get_frame(t)

            return clip.fl(lambda gf, t: zoom_in(t), apply_to=["mask"])

        elif zoom_type == "out":
            def zoom_out(t):
                scale = 1.05 - 0.05 * (t / duration)  # 1.05 to 1.0
                new_w = int(w * scale)
                new_h = int(h * scale)
                x = (new_w - w) // 2
                y = (new_h - h) // 2
                return clip.resize((new_w, new_h)).crop(x1=x, y1=y, x2=x+w, y2=y+h).get_frame(t)

            return clip.fl(lambda gf, t: zoom_out(t), apply_to=["mask"])

    except Exception:
        pass
    return clip


def _apply_real_zoom(clip, zoom_type="in"):
    """Real zoom using moviepy resize over time."""
    try:
        duration = clip.duration
        if zoom_type == "in":
            clip = clip.resize(lambda t: 1 + 0.04 * t / duration)
        else:
            clip = clip.resize(lambda t: 1.04 - 0.04 * t / duration)

        # Crop to original size after zoom
        clip = clip.crop(
            x_center=clip.w / 2,
            y_center=clip.h / 2,
            width=VIDEO_WIDTH,
            height=VIDEO_HEIGHT,
        )
    except Exception:
        pass
    return clip


def _try_text(text, fontsize, color, duration, position, start=0):
    """Create text overlay, return None if fails."""
    try:
        return (
            TextClip(
                text,
                fontsize=fontsize,
                color=color,
                font="DejaVu-Sans-Bold",
                stroke_color="black",
                stroke_width=2,
            )
            .set_position(position)
            .set_duration(duration)
            .set_start(start)
            .crossfadein(0.3)
            .crossfadeout(0.3)
        )
    except Exception:
        return None


def _make_chyron(text, duration, start):
    """Broadcast lower-third: red strap with a gold edge and white bold text,
    bottom-left above the news ticker. Returns layer clips or None."""
    try:
        txt = TextClip(str(text)[:40], fontsize=38, color="white", font="DejaVu-Sans-Bold")
        pad_x, pad_y = 26, 14
        bar_w, bar_h = txt.w + pad_x * 2, txt.h + pad_y * 2
        y = VIDEO_HEIGHT - 170 - bar_h
        edge = (ColorClip(size=(8, bar_h), color=(255, 212, 0), duration=duration)
                .set_position((52, y)).set_start(start).set_opacity(0.95)
                .crossfadein(0.25).crossfadeout(0.25))
        bar = (ColorClip(size=(bar_w, bar_h), color=(227, 18, 11), duration=duration)
               .set_position((60, y)).set_start(start).set_opacity(0.92)
               .crossfadein(0.25).crossfadeout(0.25))
        label = (txt.set_duration(duration).set_position((60 + pad_x, y + pad_y))
                 .set_start(start).crossfadein(0.25).crossfadeout(0.25))
        return [edge, bar, label]
    except Exception:
        return None


def build_advanced_video(
    audio_path: str,
    clip_paths: list,
    filename: str,
    scenes: list = None,
    title: str = "",
    film_directives: list = None,
    timeline: list = None,
    scene_clips: dict = None,
    watch_next: str = None,
    star_card: dict = None,
    sponsor_spot: tuple = None,
) -> str | None:
    """Build video with real zoom effects and scene-based editing.

    With a timeline (from scene_sync), each scene shows its own clips at the
    moment the voice talks about it, and no footage repeats.
    """
    os.makedirs(VIDEOS_DIR, exist_ok=True)
    output_path = os.path.join(VIDEOS_DIR, f"{filename}.mp4")

    try:
        audio = AudioFileClip(audio_path)
        total_dur = audio.duration
        print(f"📢 Audio: {total_dur:.1f}s ({total_dur/60:.1f}min)")

        # ── Build scene segments with zoom effects ─────────────
        film_directives = film_directives or []
        zoom_types = ["in", "out", "in", "out", "in"]  # alternating
        seg_duration = 6  # 6 seconds per clip for better zoom visibility

        if not clip_paths:
            print("⚠️  No clips — color background")
            bg = ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(10, 5, 20), duration=total_dur)
        elif timeline:
            from scene_sync import plan_scene_segments
            durations = {p: _clip_duration(p) for p in dict.fromkeys(clip_paths)}
            plan, _ = plan_scene_segments(timeline, scene_clips or {}, durations)
            fade = 0.4
            segments = []
            for i, (src, start_t, at, length) in enumerate(plan):
                # Each piece starts exactly on its time and overlaps the next by `fade`
                show = length + (fade if i < len(plan) - 1 else 0)
                try:
                    vc = VideoFileClip(src, audio=False)
                    vc = _resize_fill(vc, VIDEO_WIDTH, VIDEO_HEIGHT)
                    if vc.duration >= start_t + show:
                        vc = vc.subclip(start_t, start_t + show)
                    else:
                        vc = vc.loop(duration=show)
                    vc = vc.set_fps(FPS)
                    directive = film_directives[i % len(film_directives)] if film_directives else {}
                    zoom_hint = directive.get("zoom", "")
                    zoom = "out" if "out" in zoom_hint else "in" if ("push" in zoom_hint or "in" in zoom_hint) else zoom_types[i % len(zoom_types)]
                    vc = _apply_real_zoom(vc, zoom)
                except Exception as e:
                    print(f"⚠️  Clip {i}: {e}")
                    vc = ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(10, 5, 20), duration=show)
                if i:
                    vc = vc.crossfadein(fade)
                segments.append(vc.set_start(at))
            base = ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(10, 5, 20), duration=total_dur)
            bg = CompositeVideoClip([base] + segments, size=(VIDEO_WIDTH, VIDEO_HEIGHT)).set_duration(total_dur)

        else:
            segments = []
            # Every segment is a different, non-overlapping piece of footage
            windows, seg_duration = plan_clip_windows(clip_paths, total_dur, seg_duration)
            num_segs = len(windows)

            for i in range(num_segs):
                src, start_t = windows[i]
                try:
                    vc = VideoFileClip(src, audio=False)
                    vc = _resize_fill(vc, VIDEO_WIDTH, VIDEO_HEIGHT)

                    if vc.duration >= start_t + seg_duration:
                        vc = vc.subclip(start_t, start_t + seg_duration)
                    else:
                        vc = vc.loop(duration=seg_duration)

                    vc = vc.set_fps(FPS)

                    # Apply REAL zoom effect (alternating)
                    directive = film_directives[i % len(film_directives)] if film_directives else {}
                    zoom_hint = directive.get("zoom", "")
                    if "out" in zoom_hint:
                        zoom = "out"
                    elif "push" in zoom_hint or "in" in zoom_hint:
                        zoom = "in"
                    else:
                        zoom = zoom_types[i % len(zoom_types)]
                    vc = _apply_real_zoom(vc, zoom)

                    # Add crossfade transition
                    if segments:
                        vc = vc.crossfadein(0.5)

                    segments.append(vc)

                except Exception as e:
                    print(f"⚠️  Clip {i}: {e}")
                    segments.append(
                        ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT),
                                 color=(random.randint(5,20), random.randint(5,20), random.randint(5,20)),
                                 duration=seg_duration)
                    )

            bg = concatenate_videoclips(segments, method="compose", padding=-0.5)
            bg = bg.subclip(0, total_dur)

        # ── Text overlay layers ────────────────────────────────
        layers = [bg]

        # ── Broadcast package: vignette + cold open + impact flashes ──
        # Cinematic vignette over the whole video (subtle dark edges)
        try:
            import numpy as _np
            from moviepy.editor import ImageClip as _ImageClip
            _yy, _xx = _np.mgrid[0:VIDEO_HEIGHT, 0:VIDEO_WIDTH]
            _rr = _np.sqrt(((_xx / VIDEO_WIDTH) - 0.5) ** 2 + ((_yy / VIDEO_HEIGHT) - 0.5) ** 2)
            _alpha = (_np.clip((_rr - 0.42) / 0.38, 0, 1) * 150).astype(_np.uint8)
            _vign = _np.zeros((VIDEO_HEIGHT, VIDEO_WIDTH, 4), dtype=_np.uint8)
            _vign[..., 3] = _alpha
            layers.append(_ImageClip(_vign, transparent=True).set_duration(total_dur))
        except Exception as _ve:
            print(f"⚠️  Vignette skipped: {_ve}")
        # Cold open: darkened first seconds under the title, like a broadcast intro
        try:
            layers.append(
                ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(0, 0, 0),
                          duration=min(2.6, total_dur)).set_opacity(0.55).set_start(0)
            )
        except Exception:
            pass
        # White impact flash on every scene change (broadcast replay cut)
        try:
            for _item in (timeline or [])[1:]:
                _st = float(_item.get("start", 0))
                if 1.0 < _st < total_dur - 1.0:
                    layers.append(
                        ColorClip(size=(VIDEO_WIDTH, VIDEO_HEIGHT), color=(255, 255, 255),
                                  duration=0.12).set_opacity(0.5).set_start(_st)
                    )
        except Exception:
            pass

        # 1. Title card (first 5 seconds)
        if title:
            short_title = title[:55] + "..." if len(title) > 55 else title
            t = _try_text(short_title, 46, "white", 5, ("center", VIDEO_HEIGHT - 160), 0)
            if t:
                layers.append(t)

        # 2. Scene labels at key moments
        scene_labels = _scene_labels_from_plan(scenes, total_dur, timeline) or [
            (total_dur * 0.12, 3.5, "INSIDE THE RING", "yellow"),
            (total_dur * 0.28, 3.5, "THE FULL STORY", "white"),
            (total_dur * 0.45, 3.5, "MATCH PSYCHOLOGY", "cyan"),
            (total_dur * 0.62, 3.5, "THE MOMENT EVERYTHING CHANGED", "red"),
            (total_dur * 0.78, 3.5, "REALITY CHECK", "lime"),
            (total_dur * 0.90, 3.5, "COMMENT YOUR TAKE", "yellow"),
        ]

        for start_t, dur, text, color in scene_labels:
            if start_t + dur < total_dur:
                chyron = _make_chyron(text, dur, start_t)
                if chyron:
                    layers.extend(chyron)
                else:
                    overlay = _try_text(text, 40, color, dur, ("center", 55), start_t)
                    if overlay:
                        layers.append(overlay)

        # 2b. Featured superstar: picture-in-picture card over the fight footage
        #     (the fights keep playing full screen behind it)
        if star_card and star_card.get("photo"):
            try:
                from PIL import Image, ImageOps
                from moviepy.editor import ImageClip as _IC
                im = Image.open(star_card["photo"]).convert("RGB")
                ch = 420
                im = im.resize((max(1, int(im.width * ch / im.height)), ch))
                if im.width > 380:
                    im = im.crop(((im.width - 380) // 2, 0, (im.width - 380) // 2 + 380, ch))
                im = ImageOps.expand(im, border=6, fill=(255, 212, 0))
                card_path = os.path.splitext(star_card["photo"])[0] + "_card.png"
                im.save(card_path)
                cx, cy = VIDEO_WIDTH - im.width - 40, 120
                for st, d in star_card.get("windows", []):
                    if st + d >= total_dur:
                        continue
                    layers.append(_IC(card_path).set_duration(d).set_start(st)
                                  .set_position((cx, cy)).crossfadein(0.3).crossfadeout(0.3))
                    nm = _try_text(str(star_card.get("name", "")).upper(), 34, "white", d,
                                   (cx, cy + im.height + 8), st)
                    if nm:
                        layers.append(nm)
            except Exception as _se:
                print(f"⚠️  Star card skipped: {_se}")

        # 3. Persistent watermark + fight-night corner bug
        wm = _try_text("Fan Commentary", 28, "white", total_dur, (30, 30), 0)
        if wm:
            layers.append(wm)
        bug = _try_text("FIGHT NIGHT", 30, "red", total_dur, (VIDEO_WIDTH - 260, 30), 0)
        if bug:
            layers.append(bug)

        # 4. Disclaimer (last 35 seconds)
        link_start = max(0, total_dur - 35)
        link = _try_text(
            "Trained professionals - never try this at home",
            32, "yellow", min(35, total_dur),
            ("center", VIDEO_HEIGHT - 65),
            link_start
        )
        if link:
            layers.append(link)

        # 5. Subscribe CTA (last 12 seconds)
        sub_start = max(0, total_dur - 12)
        sub = _try_text(
            "LIKE & SUBSCRIBE for wrestling breakdowns!",
            34, "white", min(12, total_dur),
            ("center", VIDEO_HEIGHT - 115),
            sub_start
        )
        if sub:
            layers.append(sub)

        # 5b. Winner's Picks: sponsor lower-third while the voice reads the plug
        if sponsor_spot:
            try:
                import sponsor
                sp_start, sp_dur = float(sponsor_spot[0]), float(sponsor_spot[1])
                sp_dur = max(3.0, min(sp_dur, total_dur - sp_start - 0.5))
                strap = _make_chyron(sponsor.chyron(), sp_dur, sp_start)
                if strap:
                    layers.extend(strap)
                else:
                    overlay = _try_text(sponsor.chyron(), 40, "yellow", sp_dur, ("center", 55), sp_start)
                    if overlay:
                        layers.append(overlay)
                cap = _try_text(sponsor.caption(), 28, "white", sp_dur, ("center", VIDEO_HEIGHT - 120), sp_start)
                if cap:
                    layers.append(cap)
            except Exception:
                pass

        # 6. Watch-next end card (last 12 seconds, above the CTA)
        if watch_next:
            nxt = _try_text(
                ("NEXT: " + str(watch_next))[:60],
                30, "yellow", min(12, total_dur),
                ("center", VIDEO_HEIGHT - 170),
                sub_start
            )
            if nxt:
                layers.append(nxt)

        # ── Final composite + export ───────────────────────────
        final = CompositeVideoClip(layers).set_audio(audio).set_duration(total_dur)

        final.write_videofile(
            output_path,
            fps=FPS,
            codec="libx264",
            audio_codec="aac",
            preset="fast",
            threads=4,
            logger=None,
        )

        audio.close()
        final.close()

        if os.path.exists(output_path) and os.path.getsize(output_path) > 10_000:
            size_mb = os.path.getsize(output_path) / 1024 / 1024
            print(f"✅ Video: {output_path} ({size_mb:.1f}MB, {total_dur/60:.1f}min)")
            return output_path

        return None

    except Exception as e:
        print(f"❌ Video error: {e}")
        return None


def _clip_duration(path):
    try:
        vc = VideoFileClip(path, audio=False)
        d = vc.duration or 0
        vc.close()
        return d
    except Exception:
        return 0


def plan_clip_windows(clip_paths, total_dur, seg_duration=6, max_seg=12):
    """Cut clips into non-overlapping windows so no footage repeats inside a video.

    If there is not enough footage, segments get longer (up to max_seg) before
    anything is reused. Consecutive segments never come from the same clip.
    Returns (windows, seg_duration) where windows is a list of (path, start).
    """
    durations = {p: _clip_duration(p) for p in dict.fromkeys(clip_paths)}
    usable = {p: d for p, d in durations.items() if d > 0} or {p: seg_duration for p in durations}
    padding = 0.5  # concatenate overlap
    needed_time = total_dur + 1

    def cut(seg):
        per_clip = {}
        for p, d in usable.items():
            n = max(1, int(d // seg))
            offset = random.uniform(0, max(0, d - n * seg))
            starts = [offset + k * seg for k in range(n)]
            random.shuffle(starts)
            per_clip[p] = starts
        return per_clip

    def coverage(seg):
        return sum(max(1, int(d // seg)) for d in usable.values()) * (seg - padding)

    # Shortest segment length that covers the audio; if none does, the one covering the most
    lengths = [seg_duration + 0.5 * k for k in range(int((max_seg - seg_duration) * 2) + 1)]
    seg = next((s for s in lengths if coverage(s) >= needed_time), max(lengths, key=coverage))
    per_clip = cut(seg)

    # Interleave clips so the same clip never plays twice in a row
    windows, last = [], None
    pools = {p: list(s) for p, s in per_clip.items()}
    while any(pools.values()):
        choices = [p for p, s in pools.items() if s and p != last] or [p for p, s in pools.items() if s]
        p = max(choices, key=lambda c: (len(pools[c]), random.random()))
        windows.append((p, pools[p].pop()))
        last = p

    needed = math.ceil(needed_time / (seg - padding))
    if len(windows) < needed:
        print(f"⚠️  Only {len(windows)} unique segments for {needed} needed — some footage repeats")
        windows = (windows * math.ceil(needed / max(1, len(windows))))[:needed]
    return windows[:needed], seg


def _scene_labels_from_plan(scenes, total_dur, timeline=None):
    if timeline:
        # Labels appear when the voice reaches that scene
        scenes = [item["scene"] for item in timeline]
        starts = [item["start"] for item in timeline]
    else:
        starts = None
    if not scenes:
        return []
    colors = {
        "shocked": "yellow",
        "curious": "cyan",
        "confused": "white",
        "excited": "lime",
        "bored": "orange",
        "trusting": "white",
        "urgent": "red",
    }
    labels = []
    count = len(scenes)
    for idx, scene in enumerate(scenes):
        start = starts[idx] + 0.3 if starts else min(total_dur - 4, total_dur * (idx / max(1, count)))
        # text_overlay is written for this video; "subtitle" is only a style hint
        # from the studio brief (e.g. "step label") and must not appear on screen
        if starts and not (scene.get("text_overlay") or scene.get("scene")):
            continue
        text = scene.get("text_overlay") or scene.get("scene") or "NEXT STEP"
        color = colors.get(scene.get("viewer_state"), "white")
        labels.append((max(0, start), 3.5, str(text).upper()[:42], color))
    return labels

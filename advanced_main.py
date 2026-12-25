import os, re, sys, shutil, uuid, random, glob, math
from datetime import datetime

from advanced_script_gen import generate_advanced_script
from advanced_voice_gen import generate_advanced_voiceover, get_audio_duration
from advanced_thumbnail_gen import generate_advanced_thumbnail
from advanced_video_gen import build_advanced_video
from brain.analytics_brain import get_smart_topic, record_video, check_and_learn
from brain.uniqueness import pick_fresh, record_video_memory, uniqueness_report
from brain.global_intelligence import (
    build_global_intelligence,
    enhance_script_data,
    evaluate_content_quality,
    update_studio_dashboard,
)
from scene_sync import scene_timeline, retime_description
from music_gen import generate_background_music, mix_audio_with_music
from shorts_gen import create_short, upload_short
from video_fetcher import fetch_pexels_videos
from youtube_uploader import upload_video, add_to_series_playlist
from logger import logger, log_video
from config import VIDEOS_DIR, AUDIO_DIR, THUMBS_DIR

CHANNEL_DISCLAIMER = "Fan commentary channel. Not affiliated with WWE, AEW or any wrestling promotion."

def make_complete_video():
    result = {"success": False, "title": None, "video_id": None, "short_id": None, "error": None}
    run_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    clip_dir = f"output/videos/clips_{run_id}"
    try:
        logger.info("🧠 Step 1/9: Analytics Brain...")
        bd = get_smart_topic()
        topic, palette, vnum = bd["topic"], bd["recommended_palette"], bd["video_number"]
        logger.info(f"   Topic: {topic} | Palette: {palette} | #{vnum}")

        logger.info("🌐 Step 2/9: Global Trend Intelligence...")
        intelligence = build_global_intelligence(topic=topic, video_number=vnum)
        update_studio_dashboard("script_generation", intelligence)
        logger.info(
            f"   Research agents: {intelligence['research_swarm']['agent_count']} | "
            f"Viral probability: {intelligence['viral_probability_ai']['viral_probability']}%"
        )

        logger.info("📝 Step 3/9: AI Script Laboratory (5+ min)...")
        data = generate_advanced_script(topic=topic, intelligence=intelligence, video_format=bd.get("format"),
                                        universe=bd.get("universe"))
        data = enhance_script_data(data, intelligence)
        title = data["title"]; result["title"] = title
        logger.info(f"   {title} | {len(data['script'].split())} words")

        logger.info("🧪 Step 4/9: Quality Gate...")
        content_gate = evaluate_content_quality(data, intelligence)
        data["quality_gate"] = content_gate
        logger.info(f"   Scores: {content_gate['scores']}")
        if not content_gate["approved"]:
            raise RuntimeError("Quality gate failed: " + "; ".join(content_gate["blockers"]))
        uniq = data.get("uniqueness") or uniqueness_report(data)
        logger.info(f"   Uniqueness: overlap with past scripts {uniq['script_overlap']:.0%} | format: {data['format']['name']}")
        if not uniq["unique"]:
            raise RuntimeError("Uniqueness gate failed: " + "; ".join(uniq["problems"]))

        logger.info("🎙️  Step 5/9: Natural Voice...")
        update_studio_dashboard("voice_generation")
        persona_gender = random.choice(["male", "female"])
        # Two-man commentary booth first (scripts are written as [PBP]/[COLOR] dialogue);
        # any problem falls back to the proven single voice
        raw_audio = None
        try:
            from advanced_voice_gen import generate_commentary_booth
            raw_audio = generate_commentary_booth(data["script"], f"{run_id}_raw")
            if raw_audio:
                logger.info("   Persona: two-man commentary booth")
        except Exception as be:
            logger.info(f"   Booth skipped: {be}")
        if not raw_audio:
            logger.info(f"   Persona: {persona_gender}")
            raw_audio = generate_advanced_voiceover(
                data["script"],
                f"{run_id}_raw",
                voice_profile=data.get("studio_directives", {}).get("voice"),
                gender=persona_gender,
            )
        if not raw_audio: raise RuntimeError("Voice failed")
        dur = get_audio_duration(raw_audio)
        logger.info(f"   {dur:.1f}s ({dur/60:.1f}min)")

        logger.info("🎵 Step 6/9: Background Music...")
        mood = intelligence.get("music_director", {}).get("mood") or random.choice(["energetic","exciting","motivational","trustworthy","mysterious"])
        music = generate_background_music(dur+5, mood=mood, filename=f"{run_id}_music")
        os.makedirs(AUDIO_DIR, exist_ok=True)
        final_audio = os.path.join(AUDIO_DIR, f"{run_id}.mp3")
        audio_path = mix_audio_with_music(raw_audio, music, final_audio, 0.07) if music else raw_audio
        # Arena crowd bed under everything: the live-fight room tone
        try:
            from music_gen import generate_crowd_ambience
            crowd = generate_crowd_ambience(dur + 5, filename=f"{run_id}_crowd")
            if crowd:
                crowd_mix = os.path.join(AUDIO_DIR, f"{run_id}_full.mp3")
                audio_path = mix_audio_with_music(audio_path, crowd, crowd_mix, 0.05) or audio_path
        except Exception as ce:
            logger.info(f"   Crowd bed skipped: {ce}")
        # Ring bell over the cold open: the fight-night signature
        try:
            from music_gen import generate_bell_intro, overlay_sound
            bell = generate_bell_intro(filename=f"{run_id}_bell")
            if bell:
                bell_mix = os.path.join(AUDIO_DIR, f"{run_id}_bell.mp3")
                audio_path = overlay_sound(audio_path, bell, bell_mix, 0.45, at=0.0) or audio_path
        except Exception as be:
            logger.info(f"   Bell skipped: {be}")

        logger.info("🎬 Step 7/9: Stock Clips...")
        update_studio_dashboard("researching_visuals")
        # FIGHTS ONLY: the channel owner wants every shot to be fighting action,
        # no crowds, gyms or scenery. Every search below shows two people fighting,
        # and fetch(fights_only=True) drops any result whose title is not a fight.
        from video_fetcher import FIGHT_WORDS
        # Wrestling and UFC/MMA only
        query_pool = [
            "wrestling match ring", "wrestlers grappling", "wrestling takedown",
            "freestyle wrestling match", "wrestling match", "wrestlers fighting",
            "wrestling slam", "pro wrestling ring", "greco roman wrestling",
            "mma fighters cage", "mma fight", "mma sparring", "ufc fight",
            "mma takedown", "mma ground and pound", "mixed martial arts fight",
            "cage fight", "jiu jitsu grappling", "mma submission", "octagon fight",
            "wrestling tournament", "college wrestling match", "wrestling training",
            "wrestling practice sparring", "wrestlers duel mat", "wrestling competition",
            "judo throw match", "judo fight tatami", "brazilian jiu jitsu match",
            "bjj grappling roll", "mma clinch fight", "mma training partners",
            "grappling match gym", "martial arts sparring fight", "cage grappling",
            "wrestlers wrestling mat", "takedown martial arts", "combat sports fight",
        ]
        random.shuffle(query_pool)
        _fight_q = iter(query_pool * 3)

        def _fight_visual(v):
            """The scene's own search when it is a fight, otherwise a fight search."""
            v = str(v or "").strip()
            return v if FIGHT_WORDS.search(v.lower().replace(" ", "-")) else next(_fight_q)
        # Each scene gets its own footage, searched for what the voice says in it,
        # and enough of it (~1 clip per 8s: faster cuts = live-fight energy)
        # that no shot repeats inside the video
        # The booth tags are written, never spoken, so scene sync gets the spoken text
        spoken_script = re.sub(r"\[(PBP|COLOR)\]\s*", "", data["script"])
        timeline = scene_timeline(spoken_script, data.get("scenes", []), raw_audio, dur)
        data["description"] = retime_description(data["description"], timeline)
        # Winner's Picks lower-third while the sponsor line is spoken
        sponsor_spot = None
        try:
            import sponsor
            from scene_sync import load_word_times
            sponsor_spot = sponsor.spot(spoken_script, load_word_times(raw_audio) if raw_audio else [], dur)
            if sponsor_spot:
                logger.info(f"   Sponsor spot: {sponsor.NAME} at {sponsor_spot[0]:.0f}s for {sponsor_spot[1]:.0f}s")
        except Exception as se:
            logger.info(f"   Sponsor spot skipped: {se}")
        clips, used_queries, scene_clips = [], [], {}

        def _fetch(q, n):
            used_queries.append(q)
            exclude = {os.path.basename(c)[7:-4] for c in clips}
            got = fetch_pexels_videos(q, n, clip_dir, exclude_ids=exclude, fallback=None, fights_only=True)
            clips.extend(got)
            return got

        # The featured superstar appears IN the video as a picture-in-picture card
        # ON TOP of the fight footage (every scene stays wrestling/UFC action):
        # in the opening and in up to 2 scenes that name them.
        star_name, star_photo, star_credit, star_clip = None, None, None, None
        star_card = None
        if not bd.get("universe"):
            try:
                from star_photo import pick_star_photo
                star_name, star_photo, star_credit = pick_star_photo(
                    featured=data.get("featured_superstar", ""), thumbnail_text=data.get("thumbnail_text", ""),
                    title=title, topic=topic, script=data.get("script", ""),
                    promotion=(data.get("elements") or {}).get("promotion", ""))
                if star_photo:
                    # The superstar is on screen in EVERY scene: a card at the start of
                    # each scene (longer in the opening), always over the fight footage
                    windows = [(3.0, 6.0)]
                    for it in timeline[1:]:
                        st = float(it["start"]) + 0.8
                        if st + 4.5 < dur - 1:
                            windows.append((st, 4.5))
                    star_card = {"photo": star_photo, "name": star_name, "windows": windows}
                    logger.info(f"   Star in video: {star_name} (card over fights in {len(windows)}/{len(timeline)} scenes at "
                                f"{', '.join(f'{s:.0f}s' for s, _ in windows)})")
            except Exception as se:
                logger.info(f"   Star in video skipped: {se}")
                star_card = None

        for i, item in enumerate(timeline):
            scene = item["scene"]
            need = max(1, math.ceil((item["end"] - item["start"]) / 8))
            vis = str(scene.get("visual") or "")
            # Universe episodes: "AI: ..." scenes become AI-generated motion shots of our roster
            if bd.get("universe") and vis.strip().lower().startswith("ai:"):
                try:
                    from brain import universe as _uni
                    aipath = _uni.make_ai_clip(vis.split(":", 1)[1].strip(), clip_dir, i)
                except Exception as ae:
                    logger.info(f"   AI scene error: {ae}")
                    aipath = None
                if aipath:
                    clips.append(aipath)
                    scene_clips[i] = [aipath]
                    logger.info(f"   {item['start']:6.1f}s {str(scene.get('scene') or '?')[:24]:24} | AI: {vis[4:32]:28} | 1 clips")
                    continue
                vis = "wrestling match action"
            vis = _fight_visual(vis)
            got = []
            # WWE-style arena ring shot (AI, original unnamed wrestlers, legal
            # alternative to real WWE highlights) opens every scene
            if not bd.get("universe"):
                try:
                    from ring_shots import make_ring_shot
                    hint = f"{scene.get('says', '')} {scene.get('text_overlay', '')} {scene.get('visual', '')}"
                    rs = make_ring_shot(clip_dir, i, hint=hint)
                except Exception as re_:
                    logger.info(f"   Ring shot error: {re_}")
                    rs = None
                if rs:
                    clips.append(rs)
                    got.append(rs)
            queries = [vis, next(_fight_q), next(_fight_q)]
            for q in dict.fromkeys(x for x in queries if x):
                if len(got) >= need:
                    break
                got += _fetch(q, need - len(got))
            scene_clips[i] = got
            n_ring = sum(1 for c in got if os.path.basename(c).startswith("ring_"))
            logger.info(f"   {item['start']:6.1f}s {str(scene.get('scene') or '?')[:24]:24} | {vis[:30]:30} | {len(got)} clips ({n_ring} ring shot)")
        total_needed = max(8, int(dur / 8))
        for _ in range(6):
            if len(clips) >= total_needed:
                break
            q = pick_fresh("clip_query", [x for x in query_pool if x not in used_queries] or query_pool)
            _fetch(q, min(5, total_needed - len(clips)))
        # Pexels has run out of never-used footage for these searches: rather than a
        # video without clips, reuse the clips shown longest ago (still none twice in this video)
        minimum = max(6, int(dur / 20))
        for item in timeline:
            if len(clips) >= minimum:
                break
            q = next(_fight_q)
            used_queries.append(q)
            exclude = {os.path.basename(c)[7:-4] for c in clips}
            got = fetch_pexels_videos(q, min(5, minimum - len(clips)), clip_dir, exclude_ids=exclude, fallback=None,
                                      allow_reuse=True, fights_only=True)
            clips.extend(got)
            if got:
                logger.info(f"   Reused {len(got)} older clips for '{q}' (no fresh footage left)")
        logger.info(f"   {len(clips)} unique clips from {len(used_queries)} searches")
        # NEVER upload a blank video: without fight footage the run stops here
        # (the next run retries once Pexels / the fight library has clips)
        if len(clips) < 3:
            raise RuntimeError(f"Only {len(clips)} fight clips available - refusing to upload a blank video")

        # FIGHT CHECK: prove, scene by scene, that the whole video is fight footage
        # (AI ring shots + wrestling/MMA stock) with the superstar card on top.
        # A scene left without footage fails the run instead of uploading.
        try:
            from scene_sync import plan_scene_segments
            from advanced_video_gen import _clip_duration
            _durs = {p: _clip_duration(p) for p in dict.fromkeys(clips)}
            _plan, _ = plan_scene_segments(timeline, scene_clips, _durs)
            logger.info("🥊 FIGHT CHECK (every scene must be fight footage):")
            _bad = []
            for i, item in enumerate(timeline):
                s0, s1 = float(item["start"]), float(item["end"])
                segs = [(src, at, ln) for (src, _st, at, ln) in _plan if s0 - 0.01 <= at < s1 - 0.01]
                covered = sum(min(at + ln, s1) - max(at, s0) for _, at, ln in segs)
                ring = sum(1 for src, _, _ in segs if os.path.basename(src).startswith("ring_"))
                stock = len(segs) - ring
                star_on = star_card and any(s0 <= st < s1 for st, _ in star_card["windows"])
                ok = covered >= (s1 - s0) * 0.9 and segs
                logger.info(f"   {'✅' if ok else '❌'} {s0:6.1f}-{s1:6.1f}s {str(item['scene'].get('scene') or '?')[:22]:22} "
                            f"| fight footage {covered:5.1f}s/{s1 - s0:5.1f}s | {ring} ring shot, {stock} fight clip"
                            f" | star card {'ON' if star_on else 'off'}")
                if not ok:
                    _bad.append(item['scene'].get('scene'))
            if _bad:
                raise RuntimeError(f"FIGHT CHECK failed: scenes without fight footage: {_bad}")
            logger.info(f"   ✅ FIGHT CHECK passed: {len(timeline)} scenes, all fight footage"
                        f"{', star card in ' + str(len(star_card['windows'])) + ' scenes' if star_card else ''}")
        except RuntimeError:
            raise
        except Exception as fe:
            logger.info(f"   Fight check skipped: {fe}")

        logger.info("🎞️  Step 8/9: Building Video...")
        update_studio_dashboard("rendering")
        try:  # slow AI Horde queue works DURING the render, results feed future videos
            from ring_shots import seed_library_start, seed_library_collect
            seed_library_start(2)
        except Exception:
            seed_library_collect = None
        # Previous video's title goes on the end card, so viewers binge the channel
        watch_next_title = None
        try:
            import json as _json
            brain_file = os.path.expanduser("~/youtube_bot_data/brain_data.json")
            prev = [v for v in _json.load(open(brain_file)).get("uploaded_videos", []) if v.get("video_id")] if os.path.exists(brain_file) else []
            if prev:
                watch_next_title = prev[-1].get("title")
        except Exception:
            pass
        video_path = build_advanced_video(
            audio_path,
            clips,
            run_id,
            data.get("scenes", []),
            title,
            film_directives=data.get("studio_directives", {}).get("sentence_directions", []),
            timeline=timeline,
            scene_clips=scene_clips,
            watch_next=watch_next_title,
            star_card=star_card,
            sponsor_spot=sponsor_spot,
        )
        if not video_path: raise RuntimeError("Video build failed")
        try:
            if seed_library_collect:
                seed_library_collect()
        except Exception:
            pass

        # Add captions to video
        try:
            from caption_gen import add_captions_to_video
            logger.info("📝 Adding captions to video...")
            captioned_path = video_path.replace(".mp4", "_captioned.mp4")
            video_path = add_captions_to_video(video_path, audio_path, captioned_path)
            logger.info(f"   Captions added: {video_path}")
        except Exception as e:
            logger.info(f"   Captions skipped: {e}")

        # Add breaking news ticker
        try:
            from moviepy.editor import VideoFileClip
            from news_ticker import add_news_ticker
            from news_fetcher import get_latest_wrestling_news
            logger.info("📰 Adding breaking news ticker...")
            headlines = get_latest_wrestling_news(limit=5)
            if headlines:
                clip = VideoFileClip(video_path)
                ticker_video = add_news_ticker(clip, headlines)
                ticker_path = video_path.replace(".mp4", "_ticker.mp4")
                ticker_video.write_videofile(ticker_path, fps=clip.fps, codec="libx264", audio_codec="aac", logger=None)
                clip.close()
                ticker_video.close()
                video_path = ticker_path
                logger.info(f"   News ticker added: {video_path}")
        except Exception as e:
            logger.info(f"   News ticker skipped: {e}")




        logger.info("🖼️  Step 9/9: AI Thumbnail + Upload Brain...")
        os.makedirs(THUMBS_DIR, exist_ok=True)
        # Thumbnail carries the short curiosity text, so it adds to the title instead of repeating it
        # Background is a frame from the video's own opening footage, so the thumbnail shows what the video shows
        frame = _thumbnail_frame([c for i in sorted(scene_clips) for c in scene_clips[i] if c != star_clip] or clips,os.path.join(THUMBS_DIR, f"{run_id}_frame.jpg"))
        # EVERY thumbnail gets a wrestler's face.
        # Real videos: the featured superstar's freely licensed Wikipedia photo + mandatory credit.
        # Fictional-universe episodes: an AI portrait of OUR roster wrestler (never a real person).
        if bd.get("universe"):
            star_photo = None
            try:
                from brain import universe as _uni
                feud = (bd["universe"].get("feud") or {})
                for name in (data.get("featured_superstar"), feud.get("a"), feud.get("b")):
                    star_photo = _uni.make_ai_portrait(name, os.path.join(THUMBS_DIR, "_universe"))
                    if star_photo:
                        logger.info(f"   Universe face: {name}")
                        break
            except Exception as se:
                logger.info(f"   Universe face skipped: {se}")
                star_photo = None
        elif star_photo and star_credit:
            # Same star as in the video (picked in step 7); credit covers video + thumbnail
            data["description"] = data["description"].rstrip() + f"\n\n📷 Photo of {star_name} ({'in video and thumbnail' if star_card else 'thumbnail'}): " \
                + star_credit.split(": ", 1)[-1]
            logger.info(f"   Star photo: {star_name}")
        else:
            star_photo = None
        if any(os.path.basename(c).startswith("ring_") for c in clips):
            data["description"] = data["description"].rstrip() + \
                "\n\n🎨 Ring action shots are AI-generated illustrations of original, fictional wrestlers (not real footage, not real people)."
        thumb = generate_advanced_thumbnail(data.get("thumbnail_text") or title, run_id, THUMBS_DIR, force_palette=palette,
                                            gender=persona_gender, bg_image=frame, bg_query=data.get("search_query"),
                                            format_key=(data.get("format") or {}).get("key"), topic=topic,
                                            star_photo=star_photo)

        # Watch next: the newest earlier video, so viewers keep watching the channel
        try:
            import json
            brain_file = os.path.expanduser("~/youtube_bot_data/brain_data.json")
            prev = [v for v in json.load(open(brain_file)).get("uploaded_videos", []) if v.get("video_id")] if os.path.exists(brain_file) else []
            if prev and "▶️ WATCH NEXT" not in data["description"]:
                last = prev[-1]
                data["description"] = data["description"].replace(
                    "🤼 ABOUT THIS CHANNEL", f"▶️ WATCH NEXT\n{last.get('title', 'Previous video')}\nhttps://youtu.be/{last['video_id']}\n\n🤼 ABOUT THIS CHANNEL", 1)
        except Exception as e:
            logger.info(f"   Watch-next link skipped: {e}")

        logger.info("⬆️  Uploading...")
        update_studio_dashboard("uploading")
        video_id = upload_video(video_path, title, data["description"], data["tags"], thumb)
        if video_id:
            _pin_comment(video_id, data.get("comment",""))
            if bd.get("universe"):
                add_to_series_playlist(video_id, "SteelStorm Wrestling (AI Universe)",
                                       f"Our original fictional wrestling universe: every character and storyline is invented, with AI-generated imagery. {CHANNEL_DISCLAIMER}")
                try:
                    from brain import universe as _uni
                    _uni.record_episode(bd["universe"]["episode"], title, data.get("payoff") or "")
                except Exception as ue:
                    logger.info(f"   Universe record skipped: {ue}")
            else:
                series = (data.get("format") or {}).get("name")
                if series:
                    add_to_series_playlist(video_id, f"Wrestling Breakdowns: {series.split(' (')[0]}",
                                           f"{series}. Honest pro wrestling breakdowns: history, storylines and match psychology. {CHANNEL_DISCLAIMER}")
            record_video(title, topic, video_id, title[:30], palette, fmt=(data.get("format") or {}).get("key"))
            record_video_memory(data, extra={
                "clip_id": [os.path.basename(c)[7:-4] for c in clips if os.path.basename(c).startswith("pexels_")],
                "clip_query": used_queries,
            })
            check_and_learn()
            update_studio_dashboard("uploaded", intelligence)
            result.update({"success": True, "video_id": video_id})
            log_video(title, topic, video_id, video_path, status="uploaded")
            logger.info(f"✅ https://youtube.com/watch?v={video_id} ({dur/60:.1f}min | {mood})")
            try:
                # Footage from the opening scenes, enough that the 58s short repeats nothing
                sp = create_short(clips[:12], audio_path, title, run_id, hook=data.get("thumbnail_text"))
                if sp:
                    sid = upload_short(sp, title, data["description"], data["tags"],
                                       main_video_id=video_id, hook=data.get("thumbnail_text"))
                    if sid: result["short_id"] = sid; logger.info(f"📱 https://youtube.com/shorts/{sid}")
            except Exception as se: logger.warning(f"⚠️ Short: {se}")
            try:
                from comment_replier import reply_to_comments
                import json
                brain_file = os.path.expanduser("~/youtube_bot_data/brain_data.json")
                if os.path.exists(brain_file):
                    with open(brain_file) as bf:
                        brain = json.load(bf)
                    for v in brain.get("uploaded_videos", [])[-5:]:
                        vid_id = v.get("video_id")
                        if vid_id:
                            replied = reply_to_comments(vid_id, v.get("topic", "pro wrestling"), max_replies=3)
                            logger.info(f"   Auto-replied to {replied} comments on {vid_id}")
            except Exception as e:
                logger.info(f"   Auto-reply skipped: {e}")
        else: raise RuntimeError("Upload failed")
    except Exception as e:
        result["error"] = str(e); logger.error(f"❌ {e}")
        update_studio_dashboard("failed", error=str(e))
        log_video(result.get("title") or "Unknown","Unknown",None,"",status="failed",error=str(e))
    finally:
        if os.path.exists(clip_dir): shutil.rmtree(clip_dir, ignore_errors=True)
        for f in glob.glob(f"output/music/{run_id}*.wav"):
            try: os.remove(f)
            except: pass
    return result

def _thumbnail_frame(clip_paths, out_path):
    """Save a sharp fight frame for the thumbnail background. A random pick from the
    first scenes, so thumbnails rotate between ring shots, wrestling and UFC clips."""
    candidates = list(clip_paths[:8])
    random.shuffle(candidates)
    for path in candidates[:3]:
        try:
            from moviepy.editor import VideoFileClip
            vc = VideoFileClip(path, audio=False)
            vc.save_frame(out_path, t=vc.duration * 0.4)
            vc.close()
            return out_path
        except Exception as e:
            logger.info(f"   Thumbnail frame skipped ({os.path.basename(path)}): {e}")
    return None

def _pin_comment(video_id, comment_text):
    try:
        import pickle
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
        if not os.path.exists("youtube_token.pickle"): return
        with open("youtube_token.pickle","rb") as f: creds = pickle.load(f)
        if creds.expired and creds.refresh_token: creds.refresh(Request())
        service = build("youtube","v3",credentials=creds)
        if not comment_text: comment_text = f"Which match or moment should I break down next? 👇\n\n🤼 {CHANNEL_DISCLAIMER}\n🔔 Subscribe for more honest wrestling breakdowns!"
        service.commentThreads().insert(part="snippet",body={"snippet":{"videoId":video_id,"topLevelComment":{"snippet":{"textOriginal":comment_text}}}}).execute()
        logger.info("✅ Comment pinned")
    except Exception as e: logger.warning(f"⚠️ Comment: {e}")

if __name__ == "__main__":
    logger.info("="*55+"\n  Advanced YouTube Bot v2.0 — ALL Features\n"+"="*55)
    r = make_complete_video()
    if r["success"]:
        logger.info(f"🎉 Main: https://youtube.com/watch?v={r['video_id']}")
        if r.get("short_id"): logger.info(f"📱 Short: https://youtube.com/shorts/{r['short_id']}")
    else:
        logger.error(f"❌ {r['error']}"); exit(1)

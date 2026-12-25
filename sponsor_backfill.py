# ============================================================
#   SPONSOR_BACKFILL.PY — Put the Winner's Picks link on the
#   channel's OLD videos and shorts (new uploads get it at upload).
#   Runs after each bot run, a few videos at a time, newest first,
#   until every upload carries the link; then it stops costing quota.
#     SPONSOR_BACKFILL=0        turn off
#     SPONSOR_BACKFILL_MAX=20   videos updated per run (50 quota units each)
# ============================================================

import json
import os
import sys

import sponsor

STATE_FILE = os.path.expanduser("~/youtube_bot_data/sponsor_backfill.json")
MAX_PER_RUN = int(os.getenv("SPONSOR_BACKFILL_MAX", "20"))
ENABLED = sponsor.ENABLED and os.getenv("SPONSOR_BACKFILL", "1").strip().lower() not in ("0", "false", "no", "off")


def _load_state():
    try:
        with open(STATE_FILE) as f:
            return json.load(f)
    except Exception:
        return {"updated": [], "done": False}


def _save_state(state):
    try:
        os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
        with open(STATE_FILE, "w") as f:
            json.dump(state, f, indent=1)
    except Exception as e:
        print(f"⚠️ Backfill state not saved: {e}")


def list_uploads(service, limit=None):
    """All video ids on the channel's uploads playlist, newest first (1 quota unit per 50)."""
    ch = service.channels().list(part="contentDetails", mine=True).execute()
    items = ch.get("items") or []
    if not items:
        return []
    playlist = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while True:
        page = service.playlistItems().list(part="contentDetails", playlistId=playlist,
                                            maxResults=50, pageToken=token).execute()
        ids += [i["contentDetails"]["videoId"] for i in page.get("items", []) if i.get("contentDetails", {}).get("videoId")]
        token = page.get("nextPageToken")
        if not token or (limit and len(ids) >= limit):
            break
    return ids


def update_body(snippet, description):
    """The snippet fields videos.update accepts, with the new description."""
    body = {"title": snippet.get("title", ""), "description": description,
            "categoryId": snippet.get("categoryId", "17")}
    if snippet.get("tags"):
        body["tags"] = snippet["tags"]
    if snippet.get("defaultLanguage"):
        body["defaultLanguage"] = snippet["defaultLanguage"]
    if snippet.get("defaultAudioLanguage"):
        body["defaultAudioLanguage"] = snippet["defaultAudioLanguage"]
    return body


def has_sponsor_comment(service, video_id):
    """True when the channel already left a comment with the link on this video (1 quota unit)."""
    resp = service.commentThreads().list(part="snippet", videoId=video_id, searchTerms=sponsor.DOMAIN,
                                         maxResults=10, textFormat="plainText").execute()
    for t in resp.get("items", []):
        top = t.get("snippet", {}).get("topLevelComment", {}).get("snippet", {})
        if sponsor.has_link(top.get("textOriginal") or top.get("textDisplay") or ""):
            return True
    return False


def add_comment(service, video_id):
    """Post the sponsor comment as the channel (the API cannot pin it; pinning is a Studio-only action)."""
    service.commentThreads().insert(part="snippet", body={"snippet": {"videoId": video_id, "topLevelComment": {
        "snippet": {"textOriginal": sponsor.comment_text()}}}}).execute()


def backfill(service, max_updates=MAX_PER_RUN, state=None, skip_ids=()):
    """Give up to `max_updates` old videos the link in their description and an owner
    comment with it, skipping whatever is already there. Returns (updated, remaining)."""
    state = state if state is not None else _load_state()
    already = set(state.get("updated", [])) | set(skip_ids)
    ids = [v for v in list_uploads(service) if v not in already]
    updated, remaining, idx = 0, 0, 0
    while idx < len(ids):
        if updated >= max_updates:
            remaining += len(ids) - idx      # not even looked at this run
            break
        batch = ids[idx:idx + 50]
        idx += 50
        resp = service.videos().list(part="snippet", id=",".join(batch)).execute()
        for item in resp.get("items", []):
            if updated >= max_updates:
                remaining += 1
                continue
            vid, sn = item["id"], item.get("snippet", {})
            did = []
            if not sponsor.has_link(sn.get("description", "")):
                new_desc = sponsor.add_to_description(sn.get("description", ""))
                if len(new_desc) > 5000:       # YouTube's description limit
                    new_desc = new_desc[:4990].rstrip()
                service.videos().update(part="snippet", body={"id": vid, "snippet": update_body(sn, new_desc)}).execute()
                did.append("description")
            try:
                if not has_sponsor_comment(service, vid):
                    add_comment(service, vid)
                    did.append("comment")
            except Exception as ce:
                # comments disabled on that video, or a comment-API hiccup: never block the rest
                if "quota" in str(ce).lower():
                    raise
                print(f"   ⚠️ comment skipped on {vid}: {str(ce)[:120]}")
            state.setdefault("updated", []).append(vid)
            if did:
                updated += 1
                print(f"   💎 {' + '.join(did)}: https://youtu.be/{vid}  ({sn.get('title', '')[:50]})")
    state["done"] = remaining == 0
    _save_state(state)
    return updated, remaining


def main():
    if not ENABLED:
        print("Sponsor backfill off")
        return 0
    state = _load_state()
    if state.get("done"):
        print("💎 Sponsor backfill: every old video already has the link")
        return 0
    try:
        from youtube_uploader import _get_authenticated_service
        service = _get_authenticated_service()
        updated, remaining = backfill(service, MAX_PER_RUN, state)
        print(f"💎 Sponsor backfill: {updated} updated this run, {remaining} still to do")
    except Exception as e:
        # Quota or auth problems must never break the main loop
        print(f"⚠️ Sponsor backfill stopped: {str(e)[:200]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

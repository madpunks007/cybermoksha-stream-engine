"""
Daily 6-Hour Evening Peak YouTube Broadcast Rotation + Discovery Boost Engine for CYBERMOKSHA.
Runs daily 6:30 PM IST (13:00 UTC) -> 12:30 AM IST (19:00 UTC).

Includes 4 automated YouTube Live Feed & Discovery boosts:
1. Theme-matched high-CTR Title & Custom Thumbnail (`assets/thumbs/thumb_<theme>.jpg`).
2. Auto-links recent/scheduled Shorts descriptions to the active Live Broadcast URL.
3. Automated Welcome & Study Check-In Chat Bot (`liveChatMessages.insert`).
4. Optimized SEO tags, Music category (10), selfDeclaredMadeForKids=False, and auto-adds
   each day's active stream to the public "Cozy Cyber-LoFi Evening Live Radio" playlist.
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

CHANNEL_ID = "UCN9dBYToqkaQEP5MihFRG_Q"
STREAM_ID_16X9 = "N9dBYToqkaQEP5MihFRG_Q1795449764065213"  # Default stream key (16:9)
STREAM_ID_9X16 = "N9dBYToqkaQEP5MihFRG_Q1795723255731313"  # Vertical Shorts 9:16 Evening Live
PLAYLIST_TITLE = "Cozy Cyber-LoFi Evening Live Radio (6:30 PM – 12:30 AM IST)"
OLD_PLAYLIST_TITLE = "24/7 Cozy Cyber-LoFi Live Radio"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
THUMBS_DIR = os.path.join(BASE_DIR, "assets", "thumbs")

THEME_CATALOG = [
    {
        "slug": "demon",
        "title_16x9": "LIVE Rainy Tokyo Demon Lofi 🌧️ Beats to Study / Relax / Sleep To [6:30 PM – 12:30 AM IST]",
        "title_9x16": "LIVE Dark Synthwave & Cyber-LoFi 😈🎧 Evening Deep Focus Beats #shorts #lofi",
        "tags": ["dark synthwave", "demon lofi", "cyber phonk"],
    },
    {
        "slug": "snow",
        "title_16x9": "LIVE Cozy Winter Snowfall Lofi ❄️ Soft Piano & Sleep Beats [6:30 PM – 12:30 AM IST]",
        "title_9x16": "LIVE Cozy Winter Snowfall Lofi ❄️ Evening Sleep & Study Piano #shorts #lofi",
        "tags": ["winter lofi", "snowfall lofi", "cozy piano"],
    },
    {
        "slug": "treehouse",
        "title_16x9": "LIVE Rainy Rooftop Treehouse Lofi 🌧️ Cozy Rhodes Study Beats [6:30 PM – 12:30 AM IST]",
        "title_9x16": "LIVE Rainy Rooftop Hideout Lofi 🌧️☕ Evening Study Beats #shorts #lofi",
        "tags": ["rainy lofi", "rooftop lofi", "rhodes chillhop"],
    },
    {
        "slug": "neon",
        "title_16x9": "LIVE Midnight Neon Cyber-LoFi 💜 Rainy Coding & Deep Work [6:30 PM – 12:30 AM IST]",
        "title_9x16": "LIVE Neon Loft Rainy Cyber-LoFi 💜🌧️ Evening Coding & Focus #shorts #lofi",
        "tags": ["neon lofi", "cyberpunk lofi", "coding music"],
    },
    {
        "slug": "beach",
        "title_16x9": "LIVE Golden Ocean Waves Lofi 🌊 Peaceful Beach Study Beats [6:30 PM – 12:30 AM IST]",
        "title_9x16": "LIVE Ocean Waves & Sunlit Lofi 🌊☀️ Evening Peaceful Chill #shorts #lofi",
        "tags": ["ocean waves lofi", "beach lofi", "peaceful chill"],
    },
    {
        "slug": "animeman",
        "title_16x9": "LIVE Golden Hour Study Lofi 🎧 Deep Focus & Coding Beats [6:30 PM – 12:30 AM IST]",
        "title_9x16": "LIVE Golden Hour Flow State Lofi 🎧☀️ Evening Study & Coding #shorts #lofi",
        "tags": ["golden hour lofi", "deep focus music", "study with me"],
    },
]

BASE_TAGS = [
    "lofi hip hop radio",
    "beats to relax study to",
    "live lofi radio",
    "evening lofi radio",
    "study music",
    "sleep music",
    "anime lofi",
    "cyber lofi",
    "zero distraction music",
    "no mid roll ads",
    "cybermoksha",
]

CHAT_PROMPTS = [
    "🎧 Welcome to @CYBERMOKSHA247! What are you studying, coding, or working on right now? Drop your city in chat! 🌍☕",
    "🌧️ Take a deep breath — you've got this. How many hours into your focus session are you? Let's keep going together! 🔥",
    "✨ Need a reset? Hydrate, relax your shoulders, and stay in flow. Say hi in chat & share today's goal! 📚💻",
    "☕ Late-night grinders & peaceful sleepers welcome! Rate your vibe 1–10 right now in chat 🌙🎶",
]


def load_youtube_client(token_file=None):
    raw_env = os.environ.get("YOUTUBE_OAUTH_TOKEN_JSON", "").strip()
    if raw_env:
        token_data = json.loads(raw_env)
    elif token_file and os.path.exists(token_file):
        with open(token_file, "r", encoding="utf-8") as f:
            token_data = json.load(f)
    else:
        print("[-] ERROR: Neither YOUTUBE_OAUTH_TOKEN_JSON env var nor --token-file provided.")
        sys.exit(1)

    scopes = token_data.get("scopes", [])
    if not any(s in scopes for s in (
        "https://www.googleapis.com/auth/youtube",
        "https://www.googleapis.com/auth/youtube.force-ssl",
    )):
        print(f"[-] ERROR: Token scopes lack YouTube write permission. Found: {scopes}")
        sys.exit(2)

    creds = Credentials.from_authorized_user_info(token_data)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def close_and_unlist_active_broadcasts(yt, unlist=True):
    res = yt.liveBroadcasts().list(
        part="id,snippet,status,contentDetails",
        broadcastStatus="active",
        maxResults=25,
    ).execute()
    active = res.get("items", [])
    action_label = "close & unlist" if unlist else "complete (keeping PUBLIC as VOD)"
    print(f"[*] Found {len(active)} active broadcast(s) to {action_label}.")
    for bc in active:
        bid = bc["id"]
        print(f"  -> Completing active broadcast: {bid}")
        try:
            yt.liveBroadcasts().transition(broadcastStatus="complete", id=bid, part="id,status").execute()
        except Exception as e:
            print(f"     [!] transition(complete) warning for {bid}: {e}")
        if unlist:
            try:
                yt.videos().update(
                    part="status",
                    body={"id": bid, "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False}},
                ).execute()
                print(f"     [+] Archived {bid} as UNLISTED (views & watch-hours preserved).")
            except Exception as e:
                print(f"     [!] unlisted update warning for {bid}: {e}")
        else:
            print(f"     [+] Completed {bid} — kept PUBLIC as daytime VOD until next evening stream.")
    return len(active)


def unlist_completed_public_broadcasts(yt):
    """Switch any previous completed PUBLIC live stream replays to UNLISTED when a new stream starts."""
    res = yt.liveBroadcasts().list(
        part="id,snippet,status",
        broadcastStatus="completed",
        maxResults=50,
    ).execute()
    completed = res.get("items", [])
    unlisted_count = 0
    for bc in completed:
        bid = bc["id"]
        privacy = bc.get("status", {}).get("privacyStatus", "")
        if privacy == "public":
            try:
                yt.videos().update(
                    part="status",
                    body={"id": bid, "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False}},
                ).execute()
                print(f"  [+] Unlisted previous public replay: {bid} ({bc.get('snippet', {}).get('title', '')[:60]})")
                unlisted_count += 1
            except Exception as e:
                print(f"  [!] unlist warning for completed replay {bid}: {e}")
    print(f"[*] Unlisted {unlisted_count} previous public completed broadcast(s).")
    return unlisted_count


def ensure_live_playlist(yt):
    pls = yt.playlists().list(part="id,snippet", mine=True, maxResults=50).execute().get("items", [])
    pl_desc = "Daily 6-hour evening peak Cozy Cyber-LoFi, Rain, Study, Coding & Sleep Live Radio broadcasts (6:30 PM – 12:30 AM IST) on @CYBERMOKSHA247."
    for pl in pls:
        t = pl["snippet"]["title"].strip().lower()
        if t == PLAYLIST_TITLE.lower():
            return pl["id"]
        if t == OLD_PLAYLIST_TITLE.lower():
            yt.playlists().update(
                part="snippet,status",
                body={
                    "id": pl["id"],
                    "snippet": {"title": PLAYLIST_TITLE, "description": pl_desc},
                    "status": {"privacyStatus": "public"},
                },
            ).execute()
            print(f"[+] Renamed playlist {pl['id']} -> {PLAYLIST_TITLE}")
            return pl["id"]
    created = yt.playlists().insert(
        part="snippet,status",
        body={
            "snippet": {
                "title": PLAYLIST_TITLE,
                "description": pl_desc,
            },
            "status": {"privacyStatus": "public"},
        },
    ).execute()
    print(f"[+] Created public playlist: {PLAYLIST_TITLE} ({created['id']})")
    return created["id"]


def add_to_playlist(yt, playlist_id, video_id):
    try:
        yt.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        ).execute()
        print(f"  [+] Added {video_id} to playlist {PLAYLIST_TITLE}")
    except Exception as e:
        print(f"  [!] Playlist add warning for {video_id}: {e}")


def create_and_bind_broadcast(yt, title, description, tags, stream_id, thumbnail_path=None):
    scheduled_start = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    bc = yt.liveBroadcasts().insert(
        part="snippet,status,contentDetails",
        body={
            "snippet": {"title": title[:100], "description": description, "scheduledStartTime": scheduled_start},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
            "contentDetails": {
                "enableAutoStart": True,
                "enableAutoStop": False,
                "enableDvr": True,
                "monitorStream": {"enableMonitorStream": False},
            },
        },
    ).execute()
    bid = bc["id"]
    print(f"[+] Created broadcast: {bid} | {title}")

    try:
        yt.videos().update(
            part="snippet,status",
            body={
                "id": bid,
                "snippet": {"title": title[:100], "description": description, "tags": tags[:30], "categoryId": "10"},
                "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False},
            },
        ).execute()
    except Exception as e:
        print(f"  [!] SEO update warning for {bid}: {e}")

    yt.liveBroadcasts().bind(part="id,contentDetails", id=bid, streamId=stream_id).execute()
    print(f"  [+] Bound {bid} -> stream {stream_id}")

    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            yt.thumbnails().set(videoId=bid, media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg")).execute()
            print(f"  [+] Uploaded theme thumbnail: {os.path.basename(thumbnail_path)}")
        except Exception as e:
            print(f"  [!] Thumbnail warning for {bid}: {e}")

    return bid


def link_recent_shorts_to_live(yt, id_16x9, id_9x16):
    """Update recent/scheduled Shorts descriptions with direct active Live Stream URLs."""
    try:
        ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
        uploads_id = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        items = yt.playlistItems().list(part="contentDetails", playlistId=uploads_id, maxResults=15).execute().get("items", [])
        vids = [it["contentDetails"]["videoId"] for it in items]
        if not vids:
            return
        details = yt.videos().list(part="id,snippet,contentDetails", id=",".join(vids)).execute().get("items", [])
        funnel_block = (
            f"\n\n🔴 EVENING LIVE (6:30 PM – 12:30 AM IST):\n"
            f"• 9:16 Shorts Live: https://youtu.be/{id_9x16}\n"
            f"• Widescreen Live Radio: https://youtu.be/{id_16x9}"
        )
        updated = 0
        for v in details:
            vid = v["id"]
            if vid in (id_16x9, id_9x16):
                continue
            sn = v["snippet"]
            dur = v["contentDetails"].get("duration", "")
            is_short = "#shorts" in sn.get("title", "").lower() or "#shorts" in sn.get("description", "").lower() or (
                bool(re.match(r"^PT([1-5]?\dS|1M)$", dur))
            )
            if not is_short:
                continue
            desc = re.sub(r"\n\n🔴 (JOIN LIVE NOW|EVENING LIVE \(6:30 PM – 12:30 AM IST\)):.*$", "", sn.get("description", ""), flags=re.S).strip()
            new_desc = (desc + funnel_block)[:5000]
            try:
                yt.videos().update(
                    part="snippet",
                    body={
                        "id": vid,
                        "snippet": {
                            "title": sn["title"],
                            "description": new_desc,
                            "categoryId": sn.get("categoryId", "10"),
                            "tags": sn.get("tags", []),
                        },
                    },
                ).execute()
                updated += 1
            except Exception as e:
                print(f"  [!] Short link warning for {vid}: {e}")
        print(f"[+] Linked {updated} recent/scheduled Short(s) to active Live Broadcasts.")
    except Exception as e:
        print(f"[!] link_recent_shorts_to_live warning: {e}")


def post_live_chat_checkin(yt, msg_text=None):
    """Post an engaging welcome/study check-in prompt in every active broadcast's live chat."""
    if not msg_text:
        idx = int(datetime.now(timezone.utc).timestamp() // 3600) % len(CHAT_PROMPTS)
        msg_text = CHAT_PROMPTS[idx]
    res = yt.liveBroadcasts().list(part="id,snippet,status", broadcastStatus="active", maxResults=10).execute()
    active = res.get("items", [])
    print(f"[*] Posting live chat check-in to {len(active)} active broadcast(s)...")
    for bc in active:
        bid = bc["id"]
        chat_id = bc["snippet"].get("liveChatId")
        if not chat_id:
            continue
        try:
            yt.liveChatMessages().insert(
                part="snippet",
                body={
                    "snippet": {
                        "liveChatId": chat_id,
                        "type": "textMessageEvent",
                        "textMessageDetails": {"messageText": msg_text},
                    }
                },
            ).execute()
            print(f"  [+] Posted check-in to {bid} chat ({chat_id})")
        except Exception as e:
            print(f"  [!] Chat post warning for {bid}: {e}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--token-file", default=None)
    parser.add_argument("--theme-idx", type=int, default=None, help="0-5 theme index (defaults to GITHUB_RUN_NUMBER mod 6)")
    parser.add_argument("--chat-checkin", action="store_true", help="Only post a live chat check-in prompt")
    parser.add_argument("--close-only", action="store_true", help="Only complete active broadcasts (keep PUBLIC as daytime VOD)")
    args = parser.parse_args()

    yt = load_youtube_client(token_file=args.token_file)
    ch = yt.channels().list(part="id,snippet", mine=True).execute()
    items = ch.get("items", [])
    if not items or items[0]["id"] != CHANNEL_ID:
        print(f"[-] ERROR: Channel mismatch. Expected {CHANNEL_ID}, got {items}")
        sys.exit(3)
    print(f"[*] Authenticated as {items[0]['snippet']['title']} ({CHANNEL_ID})")

    if args.close_only:
        count = close_and_unlist_active_broadcasts(yt, unlist=False)
        print(f"[+] Close-only complete: {count} active broadcast(s) completed and kept PUBLIC as VOD.")
        return

    if args.chat_checkin:
        post_live_chat_checkin(yt)
        return

    run_num = int(os.environ.get("GITHUB_RUN_NUMBER", "0"))
    idx = args.theme_idx if args.theme_idx is not None else (run_num % len(THEME_CATALOG))
    theme = THEME_CATALOG[idx % len(THEME_CATALOG)]
    slug = theme["slug"]
    thumb_16x9 = os.path.join(THUMBS_DIR, f"thumb_{slug}.jpg")
    thumb_9x16 = os.path.join(THUMBS_DIR, f"live_9x16_{slug}.jpg")
    tags = list(dict.fromkeys(BASE_TAGS + theme["tags"]))

    desc_16x9 = (
        f"Welcome to @CYBERMOKSHA247 — Daily Evening {slug.title()} Cyber-LoFi Live Radio.\n"
        f"Live every day from 6:30 PM to 12:30 AM IST (6 Hours).\n"
        f"Zero Distraction. No Mid-Roll Ads. Built for deep work, studying, coding & peaceful sleep.\n\n"
        f"What are you working on today? Drop your goal & city in live chat! 🌍☕\n"
        f"#lofi #cyberlofi #studybeats #deepwork #sleepmusic #cybermoksha"
    )
    desc_9x16 = (
        f"Daily Evening Cozy {slug.title()} Cyber-LoFi Live (6:30 PM – 12:30 AM IST) on @CYBERMOKSHA247!\n"
        f"Full widescreen study & sleep mixes live every evening on our channel.\n"
        f"#shorts #lofi #cyberlofi #studybeats #cybermoksha"
    )

    print(f"[*] Rotating to theme [{idx}]: {slug} (thumbs: {os.path.basename(thumb_16x9)} / {os.path.basename(thumb_9x16)})")
    close_and_unlist_active_broadcasts(yt, unlist=True)
    unlist_completed_public_broadcasts(yt)
    id_16x9 = create_and_bind_broadcast(yt, theme["title_16x9"], desc_16x9, tags, STREAM_ID_16X9, thumbnail_path=thumb_16x9)
    id_9x16 = create_and_bind_broadcast(yt, theme["title_9x16"], desc_9x16, tags + ["shorts"], STREAM_ID_9X16, thumbnail_path=thumb_9x16)

    pl_id = ensure_live_playlist(yt)
    add_to_playlist(yt, pl_id, id_16x9)
    add_to_playlist(yt, pl_id, id_9x16)

    link_recent_shorts_to_live(yt, id_16x9, id_9x16)
    post_live_chat_checkin(yt, CHAT_PROMPTS[0])

    print("\n=== ROTATION + DISCOVERY BOOSTS COMPLETE ===")
    print(f"  Theme             : {slug} (idx={idx})")
    print(f"  16:9 Broadcast ID : {id_16x9}")
    print(f"  9:16 Broadcast ID : {id_9x16}")
    print(f"  Playlist ID       : {pl_id}")


if __name__ == "__main__":
    main()

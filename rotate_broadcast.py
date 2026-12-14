"""
24-Hour Fresh YouTube Broadcast Rotation Timer for CYBERMOKSHA.

Actions performed on each rotation:
1. Find any currently active `live` broadcasts on channel UCN9dBYToqkaQEP5MihFRG_Q,
   transition them to `complete`, and immediately set their privacy to `unlisted`
   so accumulated views and watch-hours are preserved without cluttering the Videos tab.
2. Create two brand-new public YouTube Live Broadcasts (Category: Music = 10):
   - 16:9 horizontal stream (custom thumbnail from assets/thumbnail_16x9.jpg)
   - 9:16 vertical Shorts live stream
3. Bind both new broadcasts to the existing persistent liveStream IDs so the
   running FFmpeg dual-stream connects seamlessly with zero downtime.

Requires OAuth credentials JSON with scope `https://www.googleapis.com/auth/youtube`
supplied via env var `YOUTUBE_OAUTH_TOKEN_JSON` (GitHub Actions secret) or local file
`--token-file`.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

CHANNEL_ID = "UCN9dBYToqkaQEP5MihFRG_Q"
STREAM_ID_16X9 = "N9dBYToqkaQEP5MihFRG_Q1795449764065213"      # Default stream key (16:9)
STREAM_ID_9X16 = "N9dBYToqkaQEP5MihFRG_Q1795723255731313"      # Vertical Shorts 9:16 24/7

TITLE_16X9 = "lofi hip hop radio 📚 beats to relax/study to 24/7 | Cozy Rain & Fireplace Beats 🌧️🔥"
DESC_16X9 = (
    "Welcome to CYBERMOKSHA — 24/7 cozy lofi hip hop radio, rainy fireplace ambience, "
    "and zero-distraction beats to relax, study, code, or sleep to.\n\n"
    "No mid-roll ads. Always live.\n"
    "#lofi #lofihiphop #studybeats #deepwork #rainyfireplace #cybermoksha"
)

TITLE_9X16 = "24/7 Cozy Cyber-LoFi Radio 🎧 Rainy Study & Sleep Beats #shorts #lofi"
DESC_9X16 = (
    "24/7 Cozy Cyber-LoFi Radio for late-night studying, coding, and deep sleep.\n"
    "Full widescreen stream live on CYBERMOKSHA!\n"
    "#shorts #lofi #cyberlofi #studybeats #sleepmusic #cybermoksha"
)

THUMBNAIL_16X9 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "thumbnail_16x9.jpg")
REQUIRED_SCOPES = ["https://www.googleapis.com/auth/youtube"]


def load_youtube_client(token_file=None):
    raw_env = os.environ.get("YOUTUBE_OAUTH_TOKEN_JSON", "").strip()
    if raw_env:
        token_data = json.loads(raw_env)
    elif token_file and os.path.exists(token_file):
        with open(token_file, "r", encoding="utf-8") as f:
            token_data = json.load(f)
    else:
        print("[-] ERROR: Neither YOUTUBE_OAUTH_TOKEN_JSON env var nor --token-file was provided.")
        sys.exit(1)

    scopes = token_data.get("scopes", [])
    if not any(s in scopes for s in (
        "https://www.googleapis.com/auth/youtube",
        "https://www.googleapis.com/auth/youtube.force-ssl",
    )):
        print(f"[-] ERROR: Token scopes lack YouTube live write permission. Found: {scopes}")
        print("    Re-authorize with scope: https://www.googleapis.com/auth/youtube")
        sys.exit(2)

    creds = Credentials.from_authorized_user_info(token_data)
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
    return build("youtube", "v3", credentials=creds)


def close_and_unlist_active_broadcasts(yt):
    res = yt.liveBroadcasts().list(
        part="id,snippet,status,contentDetails",
        broadcastStatus="active",
        maxResults=25,
    ).execute()
    active = res.get("items", [])
    print(f"[*] Found {len(active)} active broadcast(s) to rotate.")
    for bc in active:
        bid = bc["id"]
        title = bc["snippet"].get("title", "")
        print(f"  -> Completing active broadcast: {bid} | {title}")
        try:
            yt.liveBroadcasts().transition(
                broadcastStatus="complete",
                id=bid,
                part="id,status",
            ).execute()
        except Exception as e:
            print(f"     [!] transition(complete) warning for {bid}: {e}")
        try:
            yt.videos().update(
                part="status",
                body={
                    "id": bid,
                    "status": {
                        "privacyStatus": "unlisted",
                        "selfDeclaredMadeForKids": False,
                    },
                },
            ).execute()
            print(f"     [+] Archived {bid} as UNLISTED (views & watch-hours preserved).")
        except Exception as e:
            print(f"     [!] unlisted update warning for {bid}: {e}")


def create_and_bind_broadcast(yt, title, description, stream_id, thumbnail_path=None):
    scheduled_start = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "scheduledStartTime": scheduled_start,
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
        "contentDetails": {
            "enableAutoStart": True,
            "enableAutoStop": False,
            "enableDvr": True,
            "monitorStream": {"enableMonitorStream": False},
        },
    }
    bc = yt.liveBroadcasts().insert(
        part="snippet,status,contentDetails",
        body=body,
    ).execute()
    bid = bc["id"]
    print(f"[+] Created broadcast: {bid} | {title}")

    # Set categoryId=10 (Music) via videos.update
    try:
        yt.videos().update(
            part="snippet",
            body={
                "id": bid,
                "snippet": {
                    "title": title[:100],
                    "description": description,
                    "categoryId": "10",
                },
            },
        ).execute()
    except Exception as e:
        print(f"  [!] categoryId update warning for {bid}: {e}")

    # Bind to existing persistent liveStream ID
    yt.liveBroadcasts().bind(
        part="id,contentDetails",
        id=bid,
        streamId=stream_id,
    ).execute()
    print(f"  [+] Bound {bid} -> stream {stream_id} (enableAutoStart=True)")

    # Upload optional custom thumbnail
    if thumbnail_path and os.path.exists(thumbnail_path):
        try:
            yt.thumbnails().set(
                videoId=bid,
                media_body=MediaFileUpload(thumbnail_path, mimetype="image/jpeg"),
            ).execute()
            print(f"  [+] Uploaded custom thumbnail: {thumbnail_path}")
        except Exception as e:
            print(f"  [!] Thumbnail upload warning for {bid}: {e}")

    return bid


def main():
    parser = argparse.ArgumentParser(description="Rotate CYBERMOKSHA 24/7 YouTube Live Broadcasts")
    parser.add_argument("--token-file", default=None, help="Path to local OAuth token JSON")
    parser.add_argument("--dry-run", action="store_true", help="Only inspect active broadcasts without modifying")
    args = parser.parse_args()

    yt = load_youtube_client(token_file=args.token_file)

    ch = yt.channels().list(part="id,snippet", mine=True).execute()
    items = ch.get("items", [])
    if not items or items[0]["id"] != CHANNEL_ID:
        print(f"[-] ERROR: Authenticated channel mismatch. Expected {CHANNEL_ID}, got {items}")
        sys.exit(3)
    print(f"[*] Authenticated as {items[0]['snippet']['title']} ({CHANNEL_ID})")

    if args.dry_run:
        res = yt.liveBroadcasts().list(
            part="id,snippet,status,contentDetails",
            broadcastStatus="active",
            maxResults=25,
        ).execute()
        print(f"[DRY RUN] Active broadcasts: {len(res.get('items', []))}")
        for b in res.get("items", []):
            print(f"  - {b['id']} | stream={b['contentDetails'].get('boundStreamId')} | {b['snippet'].get('title')}")
        return

    close_and_unlist_active_broadcasts(yt)
    id_16x9 = create_and_bind_broadcast(yt, TITLE_16X9, DESC_16X9, STREAM_ID_16X9, thumbnail_path=THUMBNAIL_16X9)
    id_9x16 = create_and_bind_broadcast(yt, TITLE_9X16, DESC_9X16, STREAM_ID_9X16, thumbnail_path=None)

    print("\n=== ROTATION COMPLETE ===")
    print(f"  16:9 Broadcast ID : {id_16x9} -> stream {STREAM_ID_16X9}")
    print(f"  9:16 Broadcast ID : {id_9x16} -> stream {STREAM_ID_9X16}")


if __name__ == "__main__":
    main()

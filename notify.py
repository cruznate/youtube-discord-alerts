"""Post new YouTube uploads to Discord.

Shorts go to #shorts and long-form videos go to #youtube-uploads, each
through its own Discord webhook, pinging @Nator Nation.

Runs on a schedule in GitHub Actions. Python standard library only.

Environment variables:
  DISCORD_WEBHOOK_SHORTS   webhook URL for #shorts (GitHub secret)
  DISCORD_WEBHOOK_UPLOADS  webhook URL for #youtube-uploads (GitHub secret)
  DRY_RUN=1                print the messages instead of posting them
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---- Settings you might want to change -------------------------------------

CHANNEL_ID = "UCbIJztcGzJd9H3D2-mgnO-g"  # Cruznate
ROLE_ID = "1234945264284860499"  # @Nator Nation

# Only announce videos published within this many days. Stops old videos
# from being announced if YouTube reshuffles the feed.
MAX_AGE_DAYS = 3

# Never post more than this many alerts per feed in one run.
MAX_POSTS_PER_RUN = 3

FEEDS = {
    "shorts": {
        # UUSH = this channel's Shorts only
        "feed": f"https://www.youtube.com/feeds/videos.xml?playlist_id=UUSH{CHANNEL_ID[2:]}",
        "webhook_env": "DISCORD_WEBHOOK_SHORTS",
        "username": "YouTube Shorts",
        "avatar_url": "https://cdn.discordapp.com/avatars/1578127506400084140/57783604683eeca8b0488dc946ea65fa.png",
        "message": "<@&{role}> 👻 NEW SHORT just dropped — {title} https://youtube.com/shorts/{id}",
    },
    "uploads": {
        # UULF = this channel's long-form videos only (no Shorts, no lives)
        "feed": f"https://www.youtube.com/feeds/videos.xml?playlist_id=UULF{CHANNEL_ID[2:]}",
        "webhook_env": "DISCORD_WEBHOOK_UPLOADS",
        "username": "YouTube Video",
        "avatar_url": "https://cdn.discordapp.com/avatars/1578132970550853742/809703caaff251d463a6a7dc033000fc.png",
        "message": (
            "<@&{role}> 📼 NEW TRANSMISSION\n"
            "{title}\n"
            "https://youtu.be/{id}\n"
            "\n"
            "Watch it and let me know in the comments what you think. "
            "Keep your flashlight on, Nator Nation. 🔦"
        ),
    },
}

# ----------------------------------------------------------------------------

STATE_FILE = Path(__file__).with_name("state.json")
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}
USER_AGENT = "youtube-discord-alerts/1.0"
DRY_RUN = os.environ.get("DRY_RUN") == "1"


def http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def fetch_feed(url):
    """Return [{id, title, published}] newest first."""
    root = ET.fromstring(http(url))
    videos = []
    for entry in root.findall("atom:entry", NS):
        videos.append({
            "id": entry.findtext("yt:videoId", namespaces=NS),
            "title": entry.findtext("atom:title", namespaces=NS),
            "published": datetime.fromisoformat(entry.findtext("atom:published", namespaces=NS)),
        })
    return videos


def post_to_discord(webhook_url, cfg, video):
    content = cfg["message"].format(role=ROLE_ID, title=video["title"], id=video["id"])
    if DRY_RUN:
        print(f"  [dry run] as {cfg['username']}:\n    " + content.replace("\n", "\n    "))
        return
    body = json.dumps({
        "content": content,
        "username": cfg["username"],
        "avatar_url": cfg["avatar_url"],
        "allowed_mentions": {"roles": [ROLE_ID]},
    }).encode()
    for attempt in range(3):
        try:
            http(webhook_url + "?wait=true", data=body, headers={"Content-Type": "application/json"})
            return
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:  # rate limited: wait and retry
                time.sleep(float(e.headers.get("Retry-After", "2")) + 0.5)
                continue
            raise


def main():
    state = json.loads(STATE_FILE.read_text()) if STATE_FILE.exists() else {}
    now = datetime.now(timezone.utc)
    failed = False

    for name, cfg in FEEDS.items():
        print(f"{name}:")
        try:
            videos = fetch_feed(cfg["feed"])
        except Exception as e:  # YouTube feeds hiccup now and then; try again next run
            print(f"  could not read feed: {e}")
            continue

        seen = set(state.get(name, []))
        if not seen:
            # First run for this feed: remember what is there, announce nothing.
            state[name] = [v["id"] for v in videos]
            print(f"  first run, remembered {len(videos)} videos, nothing posted")
            continue

        new = [v for v in videos if v["id"] not in seen]
        fresh = [v for v in new if now - v["published"] <= timedelta(days=MAX_AGE_DAYS)]
        for v in new:
            if v not in fresh:
                print(f"  skipping old video {v['id']} ({v['title']})")
                seen.add(v["id"])

        webhook_url = os.environ.get(cfg["webhook_env"], "")
        if fresh and not webhook_url and not DRY_RUN:
            print(f"  {cfg['webhook_env']} is not set, cannot post")
            failed = True
            fresh = []

        # Oldest first, so alerts land in upload order.
        for v in sorted(fresh, key=lambda v: v["published"])[:MAX_POSTS_PER_RUN]:
            try:
                post_to_discord(webhook_url, cfg, v)
                seen.add(v["id"])
                print(f"  posted {v['id']} ({v['title']})")
                time.sleep(1)
            except Exception as e:
                print(f"  failed to post {v['id']}: {e}")
                failed = True
                break

        if not new:
            print("  nothing new")

        # Save only what was announced (or skipped on purpose). Anything that
        # failed or hit the per-run limit stays unseen and is tried next run.
        # Old IDs no longer in the feed are trimmed so the file stays small.
        current = [v["id"] for v in videos]
        older = [i for i in state.get(name, []) if i in seen and i not in current]
        state[name] = [i for i in current if i in seen] + older[:50]

    if not DRY_RUN:
        STATE_FILE.write_text(json.dumps(state, indent=2) + "\n")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

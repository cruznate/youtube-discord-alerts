# YouTube alerts for Nator Nation

Checks the Cruznate YouTube channel every 5 minutes and posts new uploads to Discord, pinging @Nator Nation.

- New Shorts go to `#shorts`
- New long-form videos go to `#youtube-uploads`

It runs on GitHub Actions, so it works whether or not the gaming PC is on.

## Files

- `notify.py`: the script. Message wording and settings are at the top.
- `state.json`: the videos already announced. The workflow updates it after each post.
- `.github/workflows/youtube-alerts.yml`: runs the script every 5 minutes.

## Secrets

Two repository secrets hold the Discord webhook links. They are never stored in the code.

| Secret | Webhook in Discord | Channel |
|---|---|---|
| `DISCORD_WEBHOOK_SHORTS` | Short Circuit Bot | `#shorts` |
| `DISCORD_WEBHOOK_UPLOADS` | Spidey Bot | `#youtube-uploads` |

To get a link: Discord > Server Settings > Integrations > Webhooks > click the webhook > Copy Webhook URL.

To add it: GitHub repo > Settings > Secrets and variables > Actions > New repository secret.

## Changing the messages

Edit the `message` lines in `notify.py`. Placeholders:

- `{role}`: the @Nator Nation ping
- `{title}`: the video title
- `{id}`: the video ID, used in the link

## Testing without posting

```
DRY_RUN=1 python3 notify.py
```

## Good to know

- Alerts usually land 5 to 15 minutes after a video goes public. GitHub sometimes runs scheduled jobs late.
- Videos older than 3 days are never announced, so an old video can't suddenly ping everyone.
- At most 3 alerts per channel go out per run. Any extras go out on the next run.
- If a post fails, the video is tried again on the next run.
- A scheduled Premiere may be announced when it is scheduled, not when it goes live.
- GitHub pauses schedules in public repos after 60 days with no commits. Each alert makes a commit, so this only matters if you go 60 days without uploading. If it happens, open the Actions tab and turn the workflow back on.

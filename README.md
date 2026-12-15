# Discord Live and Video Notification Bot

This bot sends Discord alerts when configured Twitch or Kick channels go live,
and when configured YouTube channels publish a new video or start a live
stream. It uses Discord webhooks, so it does not require a Discord bot token,
Developer Portal application, or slash commands.

It uses two Discord channels: one for live streams and one for YouTube
uploaded videos. It stores seen stream/video IDs in a JSON state file so alerts
are not repeated after a restart.

> **Docker users:** For setup that runs the bot in the background, see
> [Docker_setup.md](Docker_setup.md).

## Requirements

- Windows or another system with Python 3.10 or newer
- A Discord server where you can create webhooks
- Twitch developer credentials only if Twitch alerts are used
- YouTube channel IDs only if YouTube alerts are used
- Kick usernames only if Kick alerts are used

## Recommended: Use the installer

The installer downloads the application, installs Python if needed, creates a
virtual environment, installs dependencies, creates `.env`, adds a launcher,
and opens the dashboard.

### Windows

Download `installer.exe` from the latest release and run it. To build it from
this project:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\build_installer.ps1
.\dist\installer.exe
```

The installer uses `%LOCALAPPDATA%\Programs\GumbysAnnouncementBot` by default.
Use `.\dist\installer.exe --target C:\path\to\folder` to choose another folder.

### Linux

Run the standalone installer:

```sh
curl -fsSL https://raw.githubusercontent.com/rnogumby/Gumbys_Anoncement_bot/main/install.sh | bash
```

Or, from a cloned project:

```sh
./install.sh
```

The Linux installer uses `~/.local/share/gumbys-announcement-bot` by default.
Pass `--target /path/to/folder` to choose another folder. It installs Python
with the system package manager when needed.

The installer creates `.env` from `.env.example` without replacing an existing
`.env`. It also creates `run_gui.sh` on Linux or `run_gui.cmd` on Windows.

To install without opening the dashboard:

```sh
./install.sh --no-launch
```

## Manual setup

### 1. Install Python dependencies

Open PowerShell in the bot folder and run:

```powershell
py -m pip install -r requirements.txt
```

If `py` is unavailable, use:

```powershell
python -m pip install -r requirements.txt
```

### 2. Create two Discord webhooks

The bot uses one webhook for Twitch, Kick, and YouTube live alerts, and another
for YouTube uploaded videos.

For each channel:

1. Right-click the channel.
2. Select **Edit Channel > Integrations > Webhooks**.
3. Create a webhook and copy its URL.
4. Store the live-channel URL as `LIVE_WEBHOOK_URL`.
5. Store the video-channel URL as `VIDEO_WEBHOOK_URL`.

You need the **Manage Webhooks** permission in both channels. The webhook URL
acts as a secret password, so do not share it or commit it to Git.

### 3. Configure the `.env` file

Copy `.env.example` to `.env`, then enter your values.

PowerShell:

```powershell
Copy-Item .env.example .env
```

The `.env` file uses this format:

```env
LIVE_WEBHOOK_URL=
VIDEO_WEBHOOK_URL=

TWITCH_CLIENT_ID=
TWITCH_CLIENT_SECRET=
TWITCH_CHANNELS=

YOUTUBE_CHANNEL_IDS=

KICK_CHANNELS=

POLL_SECONDS=60
LIVE_CONFIRMATION_SECONDS=180
MENTION_EVERYONE=false
MENTION_ROLE_ID=
STATE_FILE=notification_state.json
```

### Discord values

`LIVE_WEBHOOK_URL`

The webhook URL for the channel that receives Twitch, Kick, and YouTube live
alerts.

`VIDEO_WEBHOOK_URL`

The webhook URL for the channel that receives YouTube uploaded videos.

`MENTION_EVERYONE`

Set to `true` to include `@everyone` in platform alerts. Set to `false` to
disable it.

`MENTION_ROLE_ID`

Optional Discord role ID to mention. Leave it blank when no role mention is
wanted.

### Twitch values

Create a Twitch application in the Twitch Developer Console to obtain:

```env
TWITCH_CLIENT_ID=
TWITCH_CLIENT_SECRET=
```

Enter Twitch usernames without `twitch.tv/`:

```env
TWITCH_CHANNELS=channel1,channel2
```

Twitch credentials and usernames are only required if Twitch monitoring is
used.

### YouTube values

Use YouTube channel IDs beginning with `UC`, not channel names or `@handles`.

```env
YOUTUBE_CHANNEL_IDS=UC_channel1_id,UC_channel2_id
```

To find your channel ID:

1. Open YouTube Studio.
2. Go to **Settings > Channel > Advanced settings**.
3. Copy the **Channel ID** beginning with `UC`.

YouTube monitoring uses YouTube's public RSS feed and public watch pages to
identify current live streams. It does not require a YouTube API key.

### Kick values

Enter Kick usernames without `kick.com/`:

```env
KICK_CHANNELS=channel1,channel2
```

Kick monitoring uses Kick's public channel endpoint and does not require a
Kick API key.

### Polling and state values

`POLL_SECONDS`

How often the bot checks platforms. The default is 60 seconds.

`LIVE_CONFIRMATION_SECONDS`

How long Twitch, Kick, or YouTube live streams must remain live before an
alert is sent. The default is 180 seconds. If a stream goes offline during
this delay, the timer resets and the alert is not sent.

`STATE_FILE`

The JSON file used to remember seen streams and videos. The default is
`notification_state.json`.

Do not delete this file if you want the bot to remember which alerts it has
already sent.

### 4. Run the bot

From the bot folder:

```powershell
python bot.py
```

To launch the 3D-style desktop dashboard:

```powershell
python gui.py
```

To build a standalone Windows executable, run:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\build_gui.ps1
```

The executable is written to `dist\GumbysAnnouncementBot.exe`. Copy `.env.example`
to `.env` beside the executable and enter your settings. The executable does not
include your `.env` file or webhook credentials.

The dashboard uses the same `.env` configuration as `bot.py`. When you launch
`gui.py` or `GumbysAnnouncementBot.exe`, the bot starts immediately—no
**Start** click is required. Use **Stop** to shut it down cleanly, **Start** to
restart it, and **Test** to send a test notification to `LIVE_WEBHOOK_URL`.

Use **Settings** in the dashboard to edit all `.env` values without opening a
text editor. The settings dialog updates the `.env` file beside the application
and applies the values immediately. Enable **Show secret values** to reveal
the webhook URLs and Twitch client secret for verification. Existing comments
and unrecognized keys in `.env` are preserved.

The console should show:

```text
Webhook notification bot started
```

Keep the PowerShell window open while the bot is running.

### 5. Test the notifications

### First-run behavior

On its first poll, the bot records existing Twitch streams, YouTube videos,
and Kick streams as already seen. This prevents old content from flooding the
Discord channel.

After the initial poll:

- Go live on a configured Twitch or Kick channel.
- Publish a new YouTube video or start a YouTube live stream.

The alert should appear within `POLL_SECONDS`.

### Test YouTube without publishing

For a controlled test, temporarily change `STATE_FILE` to a test file and
remove one video ID from its `seen_video_ids` list. This is useful for checking
Discord delivery without publishing a new video.

Do not edit the normal `notification_state.json` unless you intentionally want
to reset the bot's seen-content history.

## Uninstall

Stop the bot before removing it. In the dashboard, use **Stop**. In a
PowerShell window running `bot.py`, press `Ctrl+C`.

### Python installation

If you installed the dependencies in a virtual environment, delete that
environment. Otherwise, optionally remove the packages from your current
Python environment:

```powershell
py -m pip uninstall -r requirements.txt -y
```

If `py` is unavailable, use `python` instead.

Then delete the bot project folder. Before deleting it, decide whether to keep
`notification_state.json` (or the file named by `STATE_FILE`) to preserve the
bot's seen-content history.

Delete `.env` as well because it contains your Discord webhook URLs and other
configuration secrets.

### Standalone Windows executable

Stop the executable, then delete:

- `GumbysAnnouncementBot.exe`
- `.env`
- `notification_state.json` or the state file named by `STATE_FILE`

The executable is not installed as a Windows application, so there is no
separate uninstall entry in **Apps > Installed apps**.

### Docker installation

From the project folder, remove the container, network, and locally built
image:

```powershell
docker compose down --rmi local --volumes
```

Delete the project folder afterward. This also removes `.env` and the mounted
`notification_state.json` from the project folder. Keep the state file before
deleting the folder if you want to preserve its seen-content history.

## Troubleshooting

### `404 Not Found` or `401 Unauthorized` from a webhook

- Re-copy the webhook URL from Discord.
- Confirm the webhook was not deleted or regenerated.
- Confirm the URL is stored without extra spaces or quotes.

### The bot connects but sends no alerts

- Confirm `LIVE_WEBHOOK_URL` and `VIDEO_WEBHOOK_URL` are set correctly.
- Confirm the platform channel list is not blank.
- Confirm the state file does not already contain the stream/video ID.
- Check the console for `Unable to check`, `Unable to classify`, or
  `Unable to send webhook` messages.

### Twitch is not checked

Ensure all three values are set:

```env
TWITCH_CLIENT_ID=
TWITCH_CLIENT_SECRET=
TWITCH_CHANNELS=
```

### YouTube channel ID is invalid

The ID must begin with `UC`. A channel name, username, or `@handle` is not a
YouTube channel ID.

## Security

- Never commit `.env`.
- Never share a Discord webhook URL.
- If a webhook URL is exposed, delete it in Discord and create a replacement.

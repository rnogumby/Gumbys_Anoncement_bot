# Discord Live and Video Notification Bot

This bot sends Discord alerts when configured Twitch or Kick channels go live,
and when configured YouTube channels publish a new video or live stream.

It supports multiple Discord alert channels and multiple channels for each
platform. It stores seen stream/video IDs in a JSON state file so alerts are
not repeated after a restart.

> **Docker users:** For setup that runs the bot in the background, see
> [Docker_setup.md](Docker_setup.md).

## Requirements

- Windows or another system with Python 3.10 or newer
- A Discord application and bot token
- A Discord server where the bot is invited
- Twitch developer credentials only if Twitch alerts are used
- YouTube channel IDs only if YouTube alerts are used
- Kick usernames only if Kick alerts are used

## 1. Install Python dependencies

Open PowerShell in the bot folder and run:

```powershell
py -m pip install -r requirements.txt
```

If `py` is unavailable, use:

```powershell
python -m pip install -r requirements.txt
```

## 2. Create the Discord bot

1. Open the Discord Developer Portal.
2. Create an application.
3. Open **Bot** and add a bot user.
4. Copy the bot token.
5. Keep **Public Bot** disabled while testing.

The bot can remain private and still run in your own server.

## 3. Invite the bot to your server

[Authorize the bot](https://discord.com/oauth2/authorize?client_id=1581194316787748987&permissions=2147503104&scope=bot%20applications.commands)

Create an invite with:

- `bot`
- `applications.commands`

Use a permission integer that includes:

- View Channels
- Send Messages
- Embed Links
- Use Slash Commands
- Mention Everyone, only if `MENTION_EVERYONE=true`

The bot does not need Administrator.

After inviting it, check the target Discord channel's permissions:

1. Right-click the channel.
2. Open **Edit Channel > Permissions**.
3. Add the bot role.
4. Allow **View Channel**, **Send Messages**, and **Embed Links**.

If the channel is private, the bot role must also have permission to view it.

## 4. Configure the `.env` file

Copy `.env.example` to `.env`, then enter your values.

PowerShell:

```powershell
Copy-Item .env.example .env
```

The `.env` file uses this format:

```env
DISCORD_TOKEN=
GUILD_ID=
LIVE_ALERT_CHANNEL_IDS=
VIDEO_ALERT_CHANNEL_IDS=

TWITCH_CLIENT_ID=
TWITCH_CLIENT_SECRET=
TWITCH_CHANNELS=

YOUTUBE_CHANNEL_IDS=

KICK_CHANNELS=

POLL_SECONDS=60
MENTION_EVERYONE=false
MENTION_ROLE_ID=
STATE_FILE=notification_state.json
```

### Discord values

`DISCORD_TOKEN`

The bot token from the Discord Developer Portal.

`GUILD_ID`

Your Discord server ID. Enable Discord Developer Mode, right-click the server,
and select **Copy Server ID**.

`LIVE_ALERT_CHANNEL_IDS`

Discord channel IDs that receive Twitch and Kick live alerts. Separate multiple
IDs with commas:

```env
LIVE_ALERT_CHANNEL_IDS=123456789012345678,987654321098765432
```

`VIDEO_ALERT_CHANNEL_IDS`

Discord channel IDs that receive YouTube upload/live-stream alerts. Separate
multiple IDs with commas:

```env
VIDEO_ALERT_CHANNEL_IDS=123456789012345678,987654321098765432
```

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

YouTube monitoring uses YouTube's public RSS feed and does not require a
YouTube API key.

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

`STATE_FILE`

The JSON file used to remember seen streams and videos. The default is
`notification_state.json`.

Do not delete this file if you want the bot to remember which alerts it has
already sent.

## 5. Run the bot

From the bot folder:

```powershell
python bot.py
```

The console should show:

```text
Logged in as <bot-name>
```

Keep the PowerShell window open while the bot is running.

## 6. Test the notifications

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

## Troubleshooting

### `Missing Access` while syncing commands

The bot cannot access the configured `GUILD_ID`.

- Confirm the server ID is correct.
- Confirm the bot is invited to that server.
- Confirm the invite included `bot` and `applications.commands`.

### `403 Forbidden (error code: 50013): Missing Permissions`

The bot cannot post in the target channel.

- Enable **View Channels**, **Send Messages**, and **Embed Links** on the bot
  role.
- Add the bot role to the target channel and allow those permissions there.
- Check category permissions and channel-specific permission overrides.

### The bot connects but sends no alerts

- Confirm `LIVE_ALERT_CHANNEL_IDS` or `VIDEO_ALERT_CHANNEL_IDS` contains a
  real Discord channel ID.
- Confirm the platform channel list is not blank.
- Confirm the state file does not already contain the stream/video ID.
- Check the console for `Unable to check` or `Unable to access` messages.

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

### Discord slash command does not appear

- Confirm `GUILD_ID` is correct.
- Confirm the bot invite included `applications.commands`.
- Restart the bot and wait for command sync.
- Confirm the bot has **Use Slash Commands** permission.

## Security

- Never commit `.env`.
- Never share your Discord bot token.
- If a token is exposed, reset it in the Discord Developer Portal.

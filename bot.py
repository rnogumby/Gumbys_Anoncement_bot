import asyncio
import json
import logging
import os
import time
import xml.etree.ElementTree as ET

import aiohttp
import discord
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv


load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("gumbys_bot")


def csv_list(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


def csv_int_list(value: str | None) -> list[int]:
    return [int(item.strip()) for item in (value or "").split(",") if item.strip()]


def alert_channel_ids(name: str) -> list[int]:
    channel_ids = csv_int_list(os.getenv(name))
    if channel_ids:
        return channel_ids
    return csv_int_list(os.getenv("DISCORD_CHANNEL_ID"))


def env_int(name: str, default: int = 0) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")


DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_ID = env_int("GUILD_ID")
LIVE_ALERT_CHANNEL_IDS = alert_channel_ids("LIVE_ALERT_CHANNEL_IDS")
VIDEO_ALERT_CHANNEL_IDS = alert_channel_ids("VIDEO_ALERT_CHANNEL_IDS")
POLL_SECONDS = env_int("POLL_SECONDS", 60)
MENTION_EVERYONE = env_bool("MENTION_EVERYONE")
MENTION_ROLE_ID = env_int("MENTION_ROLE_ID")
STATE_FILE = os.getenv("STATE_FILE") or "notification_state.json"

TWITCH_CLIENT_ID = os.getenv("TWITCH_CLIENT_ID")
TWITCH_CLIENT_SECRET = os.getenv("TWITCH_CLIENT_SECRET")
TWITCH_CHANNELS = csv_list(os.getenv("TWITCH_CHANNELS"))
YOUTUBE_CHANNEL_IDS = csv_list(os.getenv("YOUTUBE_CHANNEL_IDS"))
KICK_CHANNELS = csv_list(os.getenv("KICK_CHANNELS"))

if POLL_SECONDS <= 0:
    raise ValueError("POLL_SECONDS must be greater than zero")

intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)
command_guild = discord.Object(id=GUILD_ID) if GUILD_ID else None


class NotificationState:
    def __init__(self, path: str):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict:
        if not os.path.exists(self.path):
            return {
                "twitch": {
                    "initialized_channels": [],
                    "seen_stream_ids": [],
                },
                "youtube": {
                    "initialized_channels": [],
                    "seen_video_ids": [],
                },
                "kick": {
                    "initialized_channels": [],
                    "seen_stream_ids": [],
                },
            }

        with open(self.path, "r", encoding="utf-8") as state_file:
            data = json.load(state_file)

        data.setdefault("twitch", {})
        data["twitch"].setdefault("initialized_channels", [])
        data["twitch"].setdefault("seen_stream_ids", [])
        data.setdefault("youtube", {})
        data["youtube"].setdefault("initialized_channels", [])
        data["youtube"].setdefault("seen_video_ids", [])
        data.setdefault("kick", {})
        data["kick"].setdefault("initialized_channels", [])
        data["kick"].setdefault("seen_stream_ids", [])
        return data

    def is_initialized(self, source: str, channel: str) -> bool:
        return channel in self.data[source]["initialized_channels"]

    def mark_initialized(self, source: str, channel: str) -> None:
        if channel not in self.data[source]["initialized_channels"]:
            self.data[source]["initialized_channels"].append(channel)

    def has_seen(self, source: str, item_id: str) -> bool:
        key = "seen_video_ids" if source == "youtube" else "seen_stream_ids"
        return item_id in self.data[source][key]

    def mark_seen(self, source: str, item_id: str) -> None:
        key = "seen_video_ids" if source == "youtube" else "seen_stream_ids"
        seen = self.data[source][key]
        if item_id not in seen:
            seen.append(item_id)

    def save(self) -> None:
        temporary_path = f"{self.path}.tmp"
        with open(temporary_path, "w", encoding="utf-8") as state_file:
            json.dump(self.data, state_file, indent=2)
        os.replace(temporary_path, self.path)


state = NotificationState(STATE_FILE)


class TwitchMonitor:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        client_id: str,
        client_secret: str,
    ):
        self.session = session
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token: str | None = None
        self.token_expires_at = 0.0

    async def _get_access_token(self) -> str:
        if self.access_token and time.monotonic() < self.token_expires_at:
            return self.access_token

        async with self.session.post(
            "https://id.twitch.tv/oauth2/token",
            data={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            },
            timeout=15,
        ) as response:
            response.raise_for_status()
            payload = await response.json()

        self.access_token = payload["access_token"]
        self.token_expires_at = time.monotonic() + payload["expires_in"] - 60
        return self.access_token

    async def get_live_streams(self, channels: list[str]) -> dict[str, dict]:
        token = await self._get_access_token()
        live_streams: dict[str, dict] = {}

        for index in range(0, len(channels), 100):
            batch = channels[index:index + 100]
            params = [("user_login", channel.lower()) for channel in batch]
            async with self.session.get(
                "https://api.twitch.tv/helix/streams",
                headers={
                    "Client-ID": self.client_id,
                    "Authorization": f"Bearer {token}",
                },
                params=params,
                timeout=15,
            ) as response:
                response.raise_for_status()
                payload = await response.json()

            for stream in payload.get("data", []):
                live_streams[stream["user_login"].lower()] = stream

        return live_streams


twitch_monitor: TwitchMonitor | None = None


def twitch_embed(stream: dict) -> discord.Embed:
    channel_name = stream["user_name"]
    thumbnail_url = stream["thumbnail_url"].replace("{width}", "640").replace(
        "{height}", "360"
    )
    embed = discord.Embed(
        title=f"{channel_name} is live on Twitch",
        description=stream["title"],
        url=f"https://twitch.tv/{stream['user_login']}",
        color=discord.Color.purple(),
    )
    embed.add_field(name="Game", value=stream["game_name"] or "Not set", inline=True)
    embed.add_field(
        name="Viewers",
        value=f"{stream['viewer_count']:,}",
        inline=True,
    )
    embed.set_image(url=thumbnail_url)
    embed.set_footer(text="Twitch live notification")
    return embed


def kick_embed(stream: dict, channel_name: str) -> discord.Embed:
    thumbnail = stream.get("thumbnail")
    thumbnail_url = thumbnail.get("url") if isinstance(thumbnail, dict) else None
    embed = discord.Embed(
        title=f"{channel_name} is live on Kick",
        description=stream.get("stream_title") or "Live now",
        url=f"https://kick.com/{channel_name}",
        color=discord.Color.green(),
    )
    embed.add_field(
        name="Category",
        value=stream.get("categories", [{}])[0].get("name", "Not set")
        if stream.get("categories")
        else "Not set",
        inline=True,
    )
    embed.add_field(
        name="Viewers",
        value=f"{stream.get('viewer_count', 0):,}",
        inline=True,
    )
    if thumbnail_url:
        embed.set_image(url=thumbnail_url)
    embed.set_footer(text="Kick live notification")
    return embed


def youtube_embed(entry: dict) -> discord.Embed:
    embed = discord.Embed(
        title="New YouTube upload or live stream",
        description=f"**{entry['title']}**",
        url=entry["url"],
        color=discord.Color.red(),
    )
    embed.set_author(name=entry["channel_name"])
    embed.set_image(
        url=f"https://i.ytimg.com/vi/{entry['video_id']}/hqdefault.jpg"
    )
    embed.set_footer(text="YouTube notification")
    return embed


def notification_content() -> str | None:
    if MENTION_ROLE_ID:
        return f"<@&{MENTION_ROLE_ID}>"
    if MENTION_EVERYONE:
        return "@everyone"
    return None


def notification_mentions() -> discord.AllowedMentions:
    return discord.AllowedMentions(
        everyone=MENTION_EVERYONE,
        roles=bool(MENTION_ROLE_ID),
        users=False,
    )


async def send_notification(
    channels: list[discord.abc.Messageable],
    embed: discord.Embed,
) -> bool:
    sent_any = False
    for channel in channels:
        try:
            await channel.send(
                content=notification_content(),
                embed=embed,
                allowed_mentions=notification_mentions(),
            )
            sent_any = True
        except discord.HTTPException as error:
            logger.error(
                "Unable to send notification to channel %s: %s",
                channel.id,
                error,
            )
    return sent_any


async def poll_twitch(
    session: aiohttp.ClientSession,
    channels: list[discord.abc.Messageable],
) -> None:
    global twitch_monitor

    if not TWITCH_CHANNELS:
        return
    if not TWITCH_CLIENT_ID or not TWITCH_CLIENT_SECRET:
        logger.warning(
            "TWITCH_CHANNELS is set, but TWITCH_CLIENT_ID or "
            "TWITCH_CLIENT_SECRET is missing"
        )
        return

    if twitch_monitor is None:
        twitch_monitor = TwitchMonitor(
            session,
            TWITCH_CLIENT_ID,
            TWITCH_CLIENT_SECRET,
        )
    else:
        twitch_monitor.session = session

    try:
        live_streams = await twitch_monitor.get_live_streams(TWITCH_CHANNELS)
    except (aiohttp.ClientError, asyncio.TimeoutError) as error:
        logger.error("Unable to check Twitch streams: %s", error)
        return

    changed = False
    for channel_name in TWITCH_CHANNELS:
        normalized_name = channel_name.lower()
        stream = live_streams.get(normalized_name)

        if not state.is_initialized("twitch", normalized_name):
            if stream:
                state.mark_seen("twitch", stream["id"])
            state.mark_initialized("twitch", normalized_name)
            changed = True
            continue

        if stream and not state.has_seen("twitch", stream["id"]):
            if not await send_notification(channels, twitch_embed(stream)):
                continue
            state.mark_seen("twitch", stream["id"])
            changed = True

    if changed:
        state.save()


async def poll_kick(
    session: aiohttp.ClientSession,
    channels: list[discord.abc.Messageable],
) -> None:
    if not KICK_CHANNELS:
        return

    changed = False
    for channel_name in KICK_CHANNELS:
        normalized_name = channel_name.lower()
        try:
            async with session.get(
                f"https://kick.com/api/v2/channels/{normalized_name}",
                timeout=15,
            ) as response:
                response.raise_for_status()
                payload = await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as error:
            logger.error(
                "Unable to check Kick channel %s: %s",
                channel_name,
                error,
            )
            continue

        stream = payload.get("livestream")
        if not state.is_initialized("kick", normalized_name):
            if stream:
                state.mark_seen("kick", str(stream["id"]))
            state.mark_initialized("kick", normalized_name)
            changed = True
            continue

        if stream and not state.has_seen("kick", str(stream["id"])):
            if not await send_notification(
                channels,
                kick_embed(stream, normalized_name),
            ):
                continue
            state.mark_seen("kick", str(stream["id"]))
            changed = True

    if changed:
        state.save()


def parse_youtube_feed(xml_text: str) -> list[dict]:
    namespaces = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
    }
    root = ET.fromstring(xml_text)
    entries: list[dict] = []

    for entry in root.findall("atom:entry", namespaces):
        video_id_element = entry.find("yt:videoId", namespaces)
        title_element = entry.find("atom:title", namespaces)
        link_element = entry.find("atom:link", namespaces)
        channel_element = entry.find("atom:author/atom:name", namespaces)
        if (
            video_id_element is None
            or title_element is None
            or link_element is None
            or channel_element is None
        ):
            continue

        entries.append(
            {
                "video_id": video_id_element.text or "",
                "title": title_element.text or "",
                "url": link_element.get("href", ""),
                "channel_name": channel_element.text or "",
            }
        )

    return entries


async def poll_youtube(
    session: aiohttp.ClientSession,
    channels: list[discord.abc.Messageable],
) -> None:
    changed = False

    for channel_id in YOUTUBE_CHANNEL_IDS:
        url = (
            "https://www.youtube.com/feeds/videos.xml"
            f"?channel_id={channel_id}"
        )
        try:
            async with session.get(url, timeout=15) as response:
                response.raise_for_status()
                entries = parse_youtube_feed(await response.text())
        except (
            aiohttp.ClientError,
            asyncio.TimeoutError,
            ET.ParseError,
        ) as error:
            logger.error(
                "Unable to check YouTube channel %s: %s",
                channel_id,
                error,
            )
            continue

        if not state.is_initialized("youtube", channel_id):
            for entry in entries:
                state.mark_seen("youtube", entry["video_id"])
            state.mark_initialized("youtube", channel_id)
            changed = True
            continue

        for entry in reversed(entries):
            if state.has_seen("youtube", entry["video_id"]):
                continue
            if not await send_notification(channels, youtube_embed(entry)):
                continue
            state.mark_seen("youtube", entry["video_id"])
            changed = True

    if changed:
        state.save()


@client.event
async def on_ready() -> None:
    await tree.sync(guild=command_guild)
    if (
        LIVE_ALERT_CHANNEL_IDS or VIDEO_ALERT_CHANNEL_IDS
    ) and not notification_loop.is_running():
        notification_loop.start()
    elif not LIVE_ALERT_CHANNEL_IDS and not VIDEO_ALERT_CHANNEL_IDS:
        logger.warning(
            "LIVE_ALERT_CHANNEL_IDS and VIDEO_ALERT_CHANNEL_IDS are missing; "
            "notifications are disabled"
        )
    logger.info("Logged in as %s", client.user)


async def resolve_channels(channel_ids: list[int]) -> list[discord.abc.Messageable]:
    channels: list[discord.abc.Messageable] = []
    for channel_id in channel_ids:
        try:
            channel = client.get_channel(channel_id)
            if channel is None:
                channel = await client.fetch_channel(channel_id)
        except discord.HTTPException as error:
            logger.error(
                "Unable to access notification channel %s: %s",
                channel_id,
                error,
            )
            continue

        if not isinstance(channel, discord.abc.Messageable):
            logger.error(
                "Channel %s is not message-capable",
                channel_id,
            )
            continue
        channels.append(channel)
    return channels


@tasks.loop(seconds=POLL_SECONDS)
async def notification_loop() -> None:
    live_channels = await resolve_channels(LIVE_ALERT_CHANNEL_IDS)
    video_channels = await resolve_channels(VIDEO_ALERT_CHANNEL_IDS)

    async with aiohttp.ClientSession() as session:
        await poll_twitch(session, live_channels)
        await poll_kick(session, live_channels)
        await poll_youtube(session, video_channels)


@notification_loop.before_loop
async def before_notification_loop() -> None:
    await client.wait_until_ready()


@tree.command(
    name="announce",
    description="Send an @everyone announcement to a specific channel",
    guild=command_guild,
)
@app_commands.describe(
    channel="The channel where the announcement will be posted",
    title="The title of your announcement",
    message="The main announcement text",
)
@app_commands.checks.has_permissions(administrator=True)
async def announce(
    interaction: discord.Interaction,
    channel: discord.TextChannel,
    title: str,
    message: str,
) -> None:
    embed = discord.Embed(
        title=f"📢 {title}",
        description=message,
        color=discord.Color.blurple(),
    )
    embed.set_footer(text=f"Posted by {interaction.user.display_name}")

    allowed_mentions = discord.AllowedMentions(everyone=True)

    await channel.send(
        content="@everyone",
        embed=embed,
        allowed_mentions=allowed_mentions,
    )

    await interaction.response.send_message(
        f"Announcement sent to {channel.mention}!",
        ephemeral=True,
    )


@announce.error
async def announce_error(
    interaction: discord.Interaction,
    error: app_commands.AppCommandError,
) -> None:
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message(
            "You need Administrator permissions to use this command.",
            ephemeral=True,
        )


if not DISCORD_TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing")

client.run(DISCORD_TOKEN)

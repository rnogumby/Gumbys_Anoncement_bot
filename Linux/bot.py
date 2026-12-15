import asyncio
import json
import logging
import os
import re
import sys
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import aiohttp
from dotenv import load_dotenv


def application_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resolve_state_file(value: str) -> str:
    path = Path(value)
    if getattr(sys, "frozen", False) and not path.is_absolute():
        return str(application_directory() / path)
    return str(path)


load_dotenv(application_directory() / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("notification_bot")

MAX_SEEN_IDS = 500
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


def csv_list(value: str | None) -> list[str]:
    return [item.strip() for item in (value or "").split(",") if item.strip()]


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


def reload_configuration() -> None:
    global LIVE_WEBHOOK_URL
    global VIDEO_WEBHOOK_URL
    global POLL_SECONDS
    global LIVE_CONFIRMATION_SECONDS
    global MENTION_EVERYONE
    global MENTION_ROLE_ID
    global STATE_FILE
    global TWITCH_CLIENT_ID
    global TWITCH_CLIENT_SECRET
    global TWITCH_CHANNELS
    global YOUTUBE_CHANNEL_IDS
    global KICK_CHANNELS
    global state

    load_dotenv(application_directory() / ".env", override=True)

    live_webhook_url = os.getenv("LIVE_WEBHOOK_URL")
    video_webhook_url = os.getenv("VIDEO_WEBHOOK_URL")
    poll_seconds = env_int("POLL_SECONDS", 60)
    live_confirmation_seconds = env_int("LIVE_CONFIRMATION_SECONDS", 180)
    mention_everyone = env_bool("MENTION_EVERYONE")
    mention_role_id = env_int("MENTION_ROLE_ID")
    state_file = resolve_state_file(
        os.getenv("STATE_FILE") or "notification_state.json"
    )
    twitch_client_id = os.getenv("TWITCH_CLIENT_ID")
    twitch_client_secret = os.getenv("TWITCH_CLIENT_SECRET")
    twitch_channels = csv_list(os.getenv("TWITCH_CHANNELS"))
    youtube_channel_ids = csv_list(os.getenv("YOUTUBE_CHANNEL_IDS"))
    kick_channels = csv_list(os.getenv("KICK_CHANNELS"))

    if poll_seconds <= 0:
        raise ValueError("POLL_SECONDS must be greater than zero")
    if live_confirmation_seconds <= 0:
        raise ValueError("LIVE_CONFIRMATION_SECONDS must be greater than zero")

    LIVE_WEBHOOK_URL = live_webhook_url
    VIDEO_WEBHOOK_URL = video_webhook_url
    POLL_SECONDS = poll_seconds
    LIVE_CONFIRMATION_SECONDS = live_confirmation_seconds
    MENTION_EVERYONE = mention_everyone
    MENTION_ROLE_ID = mention_role_id
    STATE_FILE = state_file
    TWITCH_CLIENT_ID = twitch_client_id
    TWITCH_CLIENT_SECRET = twitch_client_secret
    TWITCH_CHANNELS = twitch_channels
    YOUTUBE_CHANNEL_IDS = youtube_channel_ids
    KICK_CHANNELS = kick_channels

    if "state" in globals():
        state = NotificationState(STATE_FILE)
    if "pending_live_alerts" in globals():
        pending_live_alerts.clear()


reload_configuration()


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
            if len(seen) > MAX_SEEN_IDS:
                self.data[source][key] = seen[-MAX_SEEN_IDS:]

    def save(self) -> None:
        for source, key in (
            ("twitch", "seen_stream_ids"),
            ("youtube", "seen_video_ids"),
            ("kick", "seen_stream_ids"),
        ):
            self.data[source][key] = self.data[source][key][-MAX_SEEN_IDS:]

        temporary_path = f"{self.path}.tmp"
        with open(temporary_path, "w", encoding="utf-8") as state_file:
            json.dump(self.data, state_file, indent=2)
        os.replace(temporary_path, self.path)


state = NotificationState(STATE_FILE)
pending_live_alerts: dict[str, float] = {}


def live_alert_is_ready(key: str, is_live: bool) -> bool:
    if not is_live:
        pending_live_alerts.pop(key, None)
        return False

    now = time.monotonic()
    started_at = pending_live_alerts.setdefault(key, now)
    return now - started_at >= LIVE_CONFIRMATION_SECONDS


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


def twitch_embed(stream: dict) -> dict:
    channel_name = stream["user_name"]
    thumbnail_url = stream["thumbnail_url"].replace("{width}", "640").replace(
        "{height}", "360"
    )
    return {
        "title": f"{channel_name} is live on Twitch",
        "description": stream["title"],
        "url": f"https://twitch.tv/{stream['user_login']}",
        "color": 0x9146FF,
        "fields": [
            {
                "name": "Game",
                "value": stream["game_name"] or "Not set",
                "inline": True,
            },
            {
                "name": "Viewers",
                "value": f"{stream['viewer_count']:,}",
                "inline": True,
            },
        ],
        "image": {"url": thumbnail_url},
        "footer": {"text": "Twitch live notification"},
    }


def kick_embed(stream: dict, channel_name: str) -> dict:
    thumbnail = stream.get("thumbnail")
    thumbnail_url = thumbnail.get("url") if isinstance(thumbnail, dict) else None
    embed = {
        "title": f"{channel_name} is live on Kick",
        "description": stream.get("stream_title") or "Live now",
        "url": f"https://kick.com/{channel_name}",
        "color": 0x53FC18,
        "fields": [
            {
                "name": "Category",
                "value": (stream.get("categories") or [{}])[0].get(
                    "name",
                    "Not set",
                ),
                "inline": True,
            },
            {
                "name": "Viewers",
                "value": f"{stream.get('viewer_count', 0):,}",
                "inline": True,
            },
        ],
        "footer": {"text": "Kick live notification"},
    }
    if thumbnail_url:
        embed["image"] = {"url": thumbnail_url}
    return embed


def youtube_embed(entry: dict, is_live: bool) -> dict:
    return {
        "title": "New YouTube live stream"
        if is_live
        else "New video from the channel",
        "description": f"**{entry['title']}**",
        "url": entry["url"],
        "color": 0xFF0000,
        "author": {"name": entry["channel_name"]},
        "image": {
            "url": (
                "https://i.ytimg.com/vi/"
                f"{entry['video_id']}/hqdefault.jpg"
            )
        },
        "footer": {"text": "YouTube notification"},
    }


def notification_content() -> str | None:
    if MENTION_ROLE_ID:
        return f"<@&{MENTION_ROLE_ID}>"
    if MENTION_EVERYONE:
        return "@everyone"
    return None


def notification_mentions() -> dict:
    allowed_mentions = {"parse": [], "roles": []}
    if MENTION_EVERYONE:
        allowed_mentions["parse"].append("everyone")
    if MENTION_ROLE_ID:
        allowed_mentions["roles"].append(str(MENTION_ROLE_ID))
    return allowed_mentions


async def send_notification(
    session: aiohttp.ClientSession,
    webhook_url: str,
    embed: dict,
) -> bool:
    payload = {
        "embeds": [embed],
        "allowed_mentions": notification_mentions(),
    }
    content = notification_content()
    if content:
        payload["content"] = content

    try:
        async with session.post(
            webhook_url,
            json=payload,
            timeout=15,
        ) as response:
            response.raise_for_status()
    except (aiohttp.ClientError, asyncio.TimeoutError) as error:
        logger.error("Webhook delivery failed: %s", error)
        return False
    return True


async def poll_twitch(
    session: aiohttp.ClientSession,
    webhook_url: str,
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
        logger.error("Twitch poll failed: %s", error)
        return

    changed = False
    for channel_name in TWITCH_CHANNELS:
        normalized_name = channel_name.lower()
        stream = live_streams.get(normalized_name)

        if not stream:
            live_alert_is_ready(f"twitch:{normalized_name}", False)

        if not state.is_initialized("twitch", normalized_name):
            if stream:
                state.mark_seen("twitch", stream["id"])
            state.mark_initialized("twitch", normalized_name)
            changed = True
            continue

        if stream and not state.has_seen("twitch", stream["id"]):
            if not webhook_url:
                logger.warning("LIVE_WEBHOOK_URL is missing; Twitch alert skipped")
                continue
            if not live_alert_is_ready(
                f"twitch:{normalized_name}",
                True,
            ):
                continue
            if not await send_notification(
                session,
                webhook_url,
                twitch_embed(stream),
            ):
                continue
            state.mark_seen("twitch", stream["id"])
            changed = True

    if changed:
        state.save()


async def poll_kick(
    session: aiohttp.ClientSession,
    webhook_url: str,
) -> None:
    if not KICK_CHANNELS:
        return

    changed = False
    for channel_name in KICK_CHANNELS:
        normalized_name = channel_name.lower()
        try:
            async with session.get(
                f"https://kick.com/api/v2/channels/{normalized_name}",
                headers={"Accept": "application/json"},
                timeout=15,
            ) as response:
                response.raise_for_status()
                payload = await response.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as error:
            logger.error(
                "Kick request failed for %s: %s",
                channel_name,
                error,
            )
            continue

        stream = payload.get("livestream")
        if not stream:
            live_alert_is_ready(f"kick:{normalized_name}", False)

        if not state.is_initialized("kick", normalized_name):
            if stream:
                state.mark_seen("kick", str(stream["id"]))
            state.mark_initialized("kick", normalized_name)
            changed = True
            continue

        if stream and not state.has_seen("kick", str(stream["id"])):
            if not webhook_url:
                logger.warning("LIVE_WEBHOOK_URL is missing; Kick alert skipped")
                continue
            if not live_alert_is_ready(
                f"kick:{normalized_name}",
                True,
            ):
                continue
            if not await send_notification(
                session,
                webhook_url,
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
    feed = ET.fromstring(xml_text)
    entries: list[dict] = []

    for entry in feed.findall("atom:entry", namespaces):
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
    live_webhook_url: str,
    video_webhook_url: str,
) -> None:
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
                "YouTube feed failed for %s: %s",
                channel_id,
                error,
            )
            continue

        if not state.is_initialized("youtube", channel_id):
            for entry in entries:
                status = await get_youtube_status(
                    session,
                    entry["video_id"],
                )
                if status in {"live", "video"}:
                    state.mark_seen("youtube", entry["video_id"])
            state.mark_initialized("youtube", channel_id)
            state.save()
            continue

        for entry in reversed(entries):
            if state.has_seen("youtube", entry["video_id"]):
                continue
            status = await get_youtube_status(
                session,
                entry["video_id"],
            )
            if status is None or status == "upcoming":
                continue
            is_live = status == "live"
            live_key = f"youtube:{entry['video_id']}"
            if is_live and not live_alert_is_ready(live_key, True):
                continue
            if not is_live:
                live_alert_is_ready(live_key, False)
            webhook_url = live_webhook_url if is_live else video_webhook_url
            if not webhook_url:
                webhook_name = (
                    "LIVE_WEBHOOK_URL" if is_live else "VIDEO_WEBHOOK_URL"
                )
                logger.warning("%s is missing; YouTube alert skipped", webhook_name)
                continue
            if not await send_notification(
                session,
                webhook_url,
                youtube_embed(entry, is_live),
            ):
                continue
            state.mark_seen("youtube", entry["video_id"])
            state.save()


async def get_youtube_status(
    session: aiohttp.ClientSession,
    video_id: str,
) -> str | None:
    try:
        async with session.get(
            f"https://www.youtube.com/watch?v={video_id}",
            cookies={"CONSENT": "YES+cb"},
            timeout=15,
        ) as response:
            response.raise_for_status()
            html = await response.text()
    except (aiohttp.ClientError, asyncio.TimeoutError) as error:
        logger.error(
            "Could not determine YouTube status for %s: %s",
            video_id,
            error,
        )
        return None

    if re.search(r'"isLiveNow"\s*:\s*true', html):
        return "live"
    if re.search(r'"isUpcoming"\s*:\s*true', html):
        return "upcoming"
    return "video"


async def interruptible_sleep(
    seconds: int,
    stop_event: threading.Event | None,
) -> None:
    if stop_event is None:
        await asyncio.sleep(seconds)
        return

    loop = asyncio.get_running_loop()
    deadline = loop.time() + seconds
    while not stop_event.is_set():
        remaining = deadline - loop.time()
        if remaining <= 0:
            return
        await asyncio.sleep(min(remaining, 0.25))


async def notification_loop(
    session: aiohttp.ClientSession,
    stop_event: threading.Event | None = None,
) -> None:
    while stop_event is None or not stop_event.is_set():
        await poll_twitch(session, LIVE_WEBHOOK_URL or "")
        await poll_kick(session, LIVE_WEBHOOK_URL or "")
        await poll_youtube(
            session,
            LIVE_WEBHOOK_URL or "",
            VIDEO_WEBHOOK_URL or "",
        )
        await interruptible_sleep(POLL_SECONDS, stop_event)


async def main(stop_event: threading.Event | None = None) -> None:
    if not LIVE_WEBHOOK_URL:
        logger.warning(
            "LIVE_WEBHOOK_URL is missing; Twitch, Kick, and YouTube "
            "live alerts are disabled"
        )
    if not VIDEO_WEBHOOK_URL:
        logger.warning(
            "VIDEO_WEBHOOK_URL is missing; YouTube video alerts are disabled"
        )
    logger.info("Webhook notification bot started")
    async with aiohttp.ClientSession(headers=DEFAULT_HEADERS) as session:
        await notification_loop(session, stop_event)
    logger.info("Webhook notification bot stopped")


if __name__ == "__main__":
    asyncio.run(main())

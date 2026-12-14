"""Reference example for a 10/10-style bot structure.

This file is separate from bot.py and can be deleted later.
"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Awaitable, Callable, TypeVar

import aiohttp
from dotenv import load_dotenv


LOGGER = logging.getLogger("notification_bot")
T = TypeVar("T")


# Read a boolean environment value from common true/false spellings.
def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default

    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} must be true or false")


# Read an integer environment value, or use the supplied default.
def env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default

    try:
        return int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error


# Convert comma-separated environment values into a tuple.
def csv_list(value: str | None) -> tuple[str, ...]:
    return tuple(
        item.strip()
        for item in (value or "").split(",")
        if item.strip()
    )


@dataclass(frozen=True)
class Settings:
    live_webhook_url: str | None
    video_webhook_url: str | None
    poll_seconds: int
    mention_everyone: bool
    mention_role_id: int | None
    state_file: Path
    twitch_client_id: str | None
    twitch_client_secret: str | None
    twitch_channels: tuple[str, ...]
    youtube_channel_ids: tuple[str, ...]
    kick_channels: tuple[str, ...]

    @classmethod
    def from_environment(cls) -> "Settings":
        # Gather all configuration in one place for easier validation.
        poll_seconds = env_int("POLL_SECONDS", 60)
        if poll_seconds <= 0:
            raise ValueError("POLL_SECONDS must be greater than zero")

        mention_role_id = env_int("MENTION_ROLE_ID", 0) or None

        return cls(
            live_webhook_url=os.getenv("LIVE_WEBHOOK_URL"),
            video_webhook_url=os.getenv("VIDEO_WEBHOOK_URL"),
            poll_seconds=poll_seconds,
            mention_everyone=env_bool("MENTION_EVERYONE"),
            mention_role_id=mention_role_id,
            state_file=Path(
                os.getenv("STATE_FILE") or "notification_state.json"
            ),
            twitch_client_id=os.getenv("TWITCH_CLIENT_ID"),
            twitch_client_secret=os.getenv("TWITCH_CLIENT_SECRET"),
            twitch_channels=csv_list(os.getenv("TWITCH_CHANNELS")),
            youtube_channel_ids=csv_list(os.getenv("YOUTUBE_CHANNEL_IDS")),
            kick_channels=csv_list(os.getenv("KICK_CHANNELS")),
        )

    def validate(self) -> None:
        # Twitch monitoring needs both credentials when channels are configured.
        if self.twitch_channels and (
            not self.twitch_client_id
            or not self.twitch_client_secret
        ):
            raise ValueError(
                "TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET are required "
                "when TWITCH_CHANNELS is configured"
            )


class NotificationState:
    def __init__(self, path: Path):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict:
        # Start with empty platform histories on the first run.
        if not self.path.exists():
            return {
                "seen": {
                    "twitch": [],
                    "kick": [],
                    "youtube": [],
                }
            }

        with self.path.open("r", encoding="utf-8") as state_file:
            data = json.load(state_file)

        data.setdefault("seen", {})
        for source in ("twitch", "kick", "youtube"):
            data["seen"].setdefault(source, [])
        return data

    def has_seen(self, source: str, item_id: str) -> bool:
        return item_id in self.data["seen"][source]

    def mark_seen(self, source: str, item_id: str) -> None:
        seen = self.data["seen"][source]
        if item_id not in seen:
            seen.append(item_id)

    def save(self) -> None:
        # Write to a temporary file before replacing the real state file.
        temporary_path = self.path.with_suffix(f"{self.path.suffix}.tmp")
        with temporary_path.open("w", encoding="utf-8") as state_file:
            json.dump(self.data, state_file, indent=2)
        temporary_path.replace(self.path)


async def retry(
    operation: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
) -> T:
    # Retry temporary network failures with increasing delays.
    for attempt in range(attempts):
        try:
            return await operation()
        except (aiohttp.ClientError, asyncio.TimeoutError):
            if attempt == attempts - 1:
                raise
            delay = 2 ** attempt
            LOGGER.warning(
                "Request failed; retrying in %s seconds",
                delay,
            )
            await asyncio.sleep(delay)

    raise RuntimeError("Retry attempts must be greater than zero")


class WebhookClient:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        settings: Settings,
    ):
        self.session = session
        self.settings = settings

    def _allowed_mentions(self) -> dict:
        allowed = {"parse": [], "roles": []}
        if self.settings.mention_everyone:
            allowed["parse"].append("everyone")
        if self.settings.mention_role_id:
            allowed["roles"].append(str(self.settings.mention_role_id))
        return allowed

    async def send(
        self,
        webhook_url: str,
        embed: dict,
    ) -> None:
        # Build a Discord webhook payload and send it with retry behavior.
        payload = {
            "embeds": [embed],
            "allowed_mentions": self._allowed_mentions(),
        }

        if self.settings.mention_role_id:
            payload["content"] = f"<@&{self.settings.mention_role_id}>"
        elif self.settings.mention_everyone:
            payload["content"] = "@everyone"

        async def operation() -> None:
            async with self.session.post(
                webhook_url,
                json=payload,
                timeout=15,
            ) as response:
                response.raise_for_status()

        await retry(operation)


class NotificationApplication:
    def __init__(
        self,
        settings: Settings,
        state: NotificationState,
    ):
        self.settings = settings
        self.state = state
        self.stop_event = asyncio.Event()

    async def poll_once(self, webhook: WebhookClient) -> None:
        # Platform-specific monitoring would be added here.
        LOGGER.info("Poll completed")

    async def run(self) -> None:
        # Keep polling until stop() is called or the process is cancelled.
        async with aiohttp.ClientSession() as session:
            webhook = WebhookClient(session, self.settings)

            while not self.stop_event.is_set():
                try:
                    await self.poll_once(webhook)
                except (
                    aiohttp.ClientError,
                    asyncio.TimeoutError,
                    OSError,
                    ValueError,
                    KeyError,
                ):
                    LOGGER.exception("Unexpected polling error")

                try:
                    await asyncio.wait_for(
                        self.stop_event.wait(),
                        timeout=self.settings.poll_seconds,
                    )
                except asyncio.TimeoutError:
                    pass

    def stop(self) -> None:
        self.stop_event.set()


async def main() -> None:
    # Load configuration from .env when it exists.
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    # Load validated configuration and initialize application services.
    settings = Settings.from_environment()
    settings.validate()
    state = NotificationState(settings.state_file)
    application = NotificationApplication(settings, state)

    LOGGER.info("Notification bot started")
    try:
        await application.run()
    except asyncio.CancelledError:
        application.stop()
        raise
    finally:
        LOGGER.info("Notification bot stopped")


# Start the example only when this file is run directly.
if __name__ == "__main__":
    asyncio.run(main())

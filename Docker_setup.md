# Docker Setup

Docker runs the bot in a background container and restarts it unless you stop
it manually.

## 1. Install Docker

Install Docker Desktop and confirm it is running.

## 2. Create `.env`

From the project folder, copy the example configuration:

```powershell
Copy-Item .env.example .env
```

Enter your Discord token, server ID, channel IDs, and any platform
credentials needed by the bot.

## 3. Start the bot

From the project folder, run:

```powershell
docker compose up -d --build
```

This builds the image and starts the bot in the background.

## 4. Check the bot

View the container logs:

```powershell
docker compose logs -f
```

The bot should display `Logged in as <bot-name>`.

## Docker commands

```powershell
docker compose logs -f
docker compose stop
docker compose start
docker compose down
```

- `logs -f` follows the bot output.
- `stop` stops the container.
- `start` starts the existing container.
- `down` removes the container and its network.

## Updates and configuration changes

After changing the bot code or `.env`, rebuild and restart:

```powershell
docker compose up -d --build
```

The project folder is mounted into the container, so
`notification_state.json` remains on your machine.

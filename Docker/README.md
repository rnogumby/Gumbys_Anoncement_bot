# Docker installation

This guide supports Docker only.

Docker runs the bot in a background container and restarts it unless you stop
it manually.

## 1. Install Docker

Install Docker Desktop on Windows or macOS, or Docker Engine on Linux. Confirm
that Docker is running.

## 2. Download this folder

Download the `Docker` folder and enter it.

## 3. Configure

Copy the example configuration:

```sh
cp .env.example .env
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Enter your Discord webhook URLs and any platform credentials in `.env`.

Use `.env.example` as the complete list of available `.env` values.

## 4. Start

```sh
docker compose up -d --build
```

This builds the image and starts the bot in the background.

## 5. Check

```sh
docker compose logs -f
```

The logs should show `Webhook notification bot started`.

## Commands

```sh
docker compose logs -f
docker compose stop
docker compose start
docker compose down
```

- `logs -f` follows bot output.
- `stop` stops the container.
- `start` starts the existing container.
- `down` removes the container and network.

## Update

After changing the bot code or `.env`, rebuild and restart:

```sh
docker compose up -d --build
```

The project folder is mounted into the container, so
`notification_state.json` remains on your machine.

## Uninstall

```sh
docker compose down --rmi local --volumes
cd ..
rm -rf Docker
```

Keep `notification_state.json` before deleting the project folder if you want
to preserve seen-content history.

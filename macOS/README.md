# macOS installation

This guide supports macOS only.

## Install with curl

Run the installer directly:

```sh
curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repos/rnogumby/Gumbys_Anoncement_bot/contents/macOS/install.sh?ref=main" | sh
```

To choose another location:

```sh
curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repos/rnogumby/Gumbys_Anoncement_bot/contents/macOS/install.sh?ref=main" | sh -s -- --target /path/to/folder
```

To install without opening the dashboard:

```sh
curl -fsSL -H "Accept: application/vnd.github.raw+json" "https://api.github.com/repos/rnogumby/Gumbys_Anoncement_bot/contents/macOS/install.sh?ref=main" | sh -s -- --no-launch
```

## Install with install.sh

Download this `macOS` folder, then run:

```sh
./install.sh
```

The folder contains the installer and application source. The installer:

- Uses the application source included in this folder.
- Installs Python with Homebrew when needed.
- Creates a virtual environment.
- Installs dependencies.
- Creates `.env`.
- Creates `run_gui.sh`.
- Opens the dashboard.

The default install location is:

```text
~/.local/share/gumbys-announcement-bot
```

To choose another location:

```sh
./install.sh --target /path/to/folder
```

To install without opening the dashboard:

```sh
./install.sh --no-launch
```

## Configure

Open **Settings** in the dashboard and enter your Discord webhook URLs and any
platform credentials. The settings dialog writes `.env`.

Enable **Show secret values** to verify webhook URLs and the Twitch client
secret.

Use `.env.example` as the complete list of available `.env` values.

## Run

```sh
~/.local/share/gumbys-announcement-bot/run_gui.sh
```

The dashboard starts the bot automatically. Use **Stop** to stop it and
**Start** to restart it.

## Uninstall

Stop the dashboard, then delete:

```sh
rm -rf ~/.local/share/gumbys-announcement-bot
```

Keep `notification_state.json` before deleting if you want to preserve
seen-content history.

# macOS installation

This guide supports macOS only.

## 1. Download this folder

Download the `macOS` folder and enter it.

## 2. Install Python

Install Homebrew if needed, then install Python 3.10 or newer:

```sh
brew install python
```

Confirm the version:

```sh
python3 --version
```

## 3. Install

```sh
chmod +x install.sh
./install.sh
```

The folder contains the application source, installer, requirements, and
example configuration. The installer creates a virtual environment and
launches the dashboard.

## 4. Configure

Open **Settings** in the dashboard and enter your Discord webhook URLs and any
platform credentials. The settings dialog writes `.env`.

Enable **Show secret values** to verify webhook URLs and the Twitch client
secret.

Use `.env.example` as the complete list of available `.env` values.

The dashboard starts the bot automatically. Use **Stop** to stop it and
**Start** to restart it.

## Uninstall

Stop the dashboard and delete this folder:

```sh
cd ..
rm -rf macOS
```

Keep `notification_state.json` before deleting if you want to preserve
seen-content history.

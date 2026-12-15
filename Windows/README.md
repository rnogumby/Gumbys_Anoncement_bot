# Windows installation

This guide supports Windows only.

## Install with installer.exe

Download this `Windows` folder and run `installer.exe`.

The installer:

- Uses the application source bundled in `installer.exe`.
- Installs Python when needed.
- Creates a virtual environment.
- Installs dependencies.
- Creates `.env`.
- Adds a Start Menu shortcut and launcher.
- Opens the dashboard.

The default install location is:

```text
%LOCALAPPDATA%\Programs\GumbysAnnouncementBot
```

When you run `installer.exe` without arguments, it opens a Windows folder
picker so you can choose the installation directory. Cancel the picker to use
the default location.

To choose a location without an interactive prompt, run:

```powershell
.\installer.exe --target C:\path\to\folder
```

To install without opening the dashboard:

```powershell
.\installer.exe --no-launch
```

## Build installer.exe from source

From this folder:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\build_installer.ps1
.\installer.exe
```

## Build the dashboard executable

From this folder:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\build_gui.ps1
```

The executable is written to `GumbysAnnouncementBot.exe`. Copy
`.env.example` to `.env` beside the executable and enter your settings.

## Configure

Open **Settings** in the dashboard and enter your Discord webhook URLs and any
platform credentials. The settings dialog writes the application `.env` file.

Enable **Show secret values** to verify webhook URLs and the Twitch client
secret.

Use `.env.example` as the complete list of available `.env` values.

## Run

Use the Start Menu shortcut or:

```powershell
& "$env:LOCALAPPDATA\Programs\GumbysAnnouncementBot\run_gui.cmd"
```

The dashboard starts the bot automatically. Use **Stop** to stop it and
**Start** to restart it.

## Uninstall

Download this `Windows` folder and run `uninstall.exe`. It removes the
application directory, the Start Menu shortcut, and the Python 3.14 user
installation when the installer created it.

To uninstall a custom installation location:

```powershell
.\uninstall.exe --target C:\path\to\folder
```

## Build uninstall.exe from source

From this folder:

```powershell
powershell.exe -ExecutionPolicy Bypass -File .\build_uninstaller.ps1
.\uninstall.exe
```

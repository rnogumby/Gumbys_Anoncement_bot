# Privacy Policy

Effective date: December 12, 2026

This Privacy Policy describes how the Gumbys Announcement Bot processes data.

## Information processed

The bot processes:

- Discord server, channel, and role IDs configured by the bot operator.
- Discord announcement text and titles entered through `/announce`.
- The Discord display name shown in the `/announce` embed footer.
- Configured Twitch usernames, YouTube channel IDs, and Kick usernames.
- Twitch stream IDs, YouTube video IDs, and Kick stream IDs used to prevent
  duplicate alerts.

The bot does not read Discord messages or store Discord user profiles.

## How information is used

The bot uses this information to:

- Post automatic Twitch, Kick, and YouTube alerts to configured Discord
  channels.
- Post manual `/announce` messages requested by an Administrator.
- Remember which platform content has already been announced.

Announcement text and titles are posted to Discord. The bot does not store
them in a database.

## Storage

The bot stores seen platform IDs and initialized channel names in a local
`notification_state.json` file. This file is not committed to GitHub.

The bot operator is responsible for securing the local configuration,
including the Discord bot token and `.env` file.

## Third-party services

The bot connects to Discord and the configured platform services:

- Discord
- Twitch
- YouTube
- Kick

Those services process requests according to their own privacy policies.

## Removal

A Discord server administrator can remove the bot from the server at any time.
The bot operator can delete the local state file to remove saved platform IDs.

## Contact

For privacy questions or requests, open an issue in the project repository:

<https://github.com/rnogumby/Gumbys_Anoncement_bot/issues>

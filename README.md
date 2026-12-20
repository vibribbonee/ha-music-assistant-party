<img src="custom_components/music_assistant_party/brand/icon.png" alt="" width="64" height="64" align="right">

# Music Assistant Party

Music Assistant's party mode on a Home Assistant dashboard: control the party player, show guests a QR code to add songs, and cap the volume.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=ha-music-assistant-party&category=integration)

![Party controls and the guest QR code](docs/party.jpg)

## What you get

- **`media_player.music_assistant_party`**: whichever player the party is on. Works with any media card, and follows the party to another player.
- **Guest link** sensor and **QR code** image. The QR code is made inside Home Assistant; the link never goes to an online QR service.
- **Maximum volume** (under **Configure**). Turning it up further, from anywhere, goes back down to the limit.

With the Music Assistant integration installed, the track, cover and playback state come from it live. Without it, the controls still work.

## Setup

1. Install with the button above and restart Home Assistant.
2. **Settings → Devices & services → Add integration → Music Assistant Party.** The server address is filled in from the Music Assistant integration; add a long-lived token from your Music Assistant server.

If the token stops working, Home Assistant asks for a new one.

## License

[MIT](LICENSE)

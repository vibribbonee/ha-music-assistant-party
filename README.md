<img src="custom_components/music_assistant_party/brand/icon.png" alt="" width="64" height="64" align="right">

# Music Assistant Party

Follow Music Assistant's party mode in Home Assistant: the player the party is on, the link guests use to join, a QR code for that link, and a volume limit so guests can't turn it all the way up.

[![Add to Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=vibribbonee&repository=ha-music-assistant-party&category=integration)

## What you get

| Entity | What it does |
| --- | --- |
| `media_player.music_assistant_party` | Whichever player the party is on. Play, pause, skip, volume and mute work on it, so any media card can control the party. It follows the party when it moves to another player. |
| `sensor.music_assistant_party_guest_link` | The link guests open to join and add songs. |
| `image.music_assistant_party_guest_qr_code` | A QR code for that link, drawn inside Home Assistant. The link is never sent to an online QR service. |

**Maximum volume** (under **Configure**) caps the party player. Setting the volume above it sets the limit instead, and if someone turns the speaker up in the Music Assistant app or on the device, it is turned back down to the limit.

Playback state, the track and the cover come live from the Music Assistant integration when it is installed, so nothing extra is polled. Without it, controls still work and are sent to the server directly. The party player and guest link are checked every 30 seconds.

## Setup

1. Install with the button above (or add the custom repository in the Marketplace, category Integration) and restart Home Assistant.
2. Add **Music Assistant Party** under **Settings → Devices & services**. The server address is filled in from the Music Assistant integration when it is set up; add a long-lived token from your Music Assistant server.
3. Optionally set a **Maximum volume** under **Configure**.

If the token stops working, Home Assistant asks for a new one under **Settings → Repairs**/**Devices & services**.

## Contributing

Pull requests are welcome. Describe the change and how you tested it.

## License

[MIT](LICENSE)

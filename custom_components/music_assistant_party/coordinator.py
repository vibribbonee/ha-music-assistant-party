"""Which player is the party player, and the link guests join with."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import AuthenticationError, MusicAssistantApi, MusicAssistantError
from .const import CONF_MAX_VOLUME, DEFAULT_MAX_VOLUME, DOMAIN, UPDATE_SECONDS

_LOGGER = logging.getLogger(__name__)


@dataclass
class Party:
    player_id: str | None
    guest_url: str | None


class PartyCoordinator(DataUpdateCoordinator[Party]):
    """Two small requests every half minute; playback itself is followed live."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: MusicAssistantApi) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN,
                         update_interval=timedelta(seconds=UPDATE_SECONDS))
        self.api = api

    async def _async_update_data(self) -> Party:
        try:
            player_id, url = await self.api.party()
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except MusicAssistantError as err:
            raise UpdateFailed(str(err)) from err
        return Party(player_id, url)

    @property
    def max_volume(self) -> float:
        """0–1, from the options."""
        return max(1, min(100, int(self.config_entry.options.get(CONF_MAX_VOLUME, DEFAULT_MAX_VOLUME)))) / 100

    def player_entity_id(self) -> str | None:
        """The Music Assistant integration's entity for the party player, if installed."""
        player_id = self.data.player_id if self.data else None
        if not player_id:
            return None
        return er.async_get(self.hass).async_get_entity_id("media_player", "music_assistant", player_id)

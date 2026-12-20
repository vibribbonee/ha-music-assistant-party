"""media_player.party: whichever player the party is on, with a volume limit."""
from __future__ import annotations

from homeassistant.components.media_player import (
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import MusicAssistantError
from .const import DOMAIN
from .coordinator import PartyCoordinator

PARTY_FEATURES = (
    MediaPlayerEntityFeature.PLAY | MediaPlayerEntityFeature.PAUSE | MediaPlayerEntityFeature.STOP
    | MediaPlayerEntityFeature.NEXT_TRACK | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.VOLUME_SET | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_STEP
)
_MIRRORED = (
    "media_title", "media_artist", "media_album_name", "media_duration",
    "media_position", "media_position_updated_at", "media_content_type",
)


def device_info(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(identifiers={(DOMAIN, entry.entry_id)}, name="Music Assistant Party",
                      manufacturer="Music Assistant", entry_type=DeviceEntryType.SERVICE)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([PartyPlayer(entry.runtime_data, entry)])


class PartyPlayer(CoordinatorEntity[PartyCoordinator], MediaPlayerEntity):
    """Follows the party player live; commands go to it, volume never above the limit."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_icon = "mdi:party-popper"

    def __init__(self, coordinator: PartyCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_player"
        self._attr_device_info = device_info(entry)
        self._followed: str | None = None
        self._unsub_follow = None

    # The player Home Assistant already has for the party (Music Assistant
    # integration), if any. Without it, commands go to the server directly.
    def _target(self):
        entity_id = self.coordinator.player_entity_id()
        return self.hass.states.get(entity_id) if entity_id else None

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data and self.coordinator.data.player_id)

    @property
    def state(self):
        target = self._target()
        if target is None:
            # Without the Music Assistant integration the playback state is unknown:
            # "on" says the party is there without claiming it is idle.
            return MediaPlayerState.ON if self.available else None
        try:
            return MediaPlayerState(target.state)
        except ValueError:
            return None

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        return PARTY_FEATURES

    @property
    def volume_level(self) -> float | None:
        target = self._target()
        return target.attributes.get("volume_level") if target else None

    @property
    def is_volume_muted(self) -> bool | None:
        target = self._target()
        return target.attributes.get("is_volume_muted") if target else None

    @property
    def media_image_hash(self) -> str | None:
        target = self._target()
        return target.attributes.get("entity_picture") if target else None

    async def async_get_media_image(self):
        entity = self._target_entity()
        if entity is None:
            return None, None
        return await entity.async_get_media_image()

    def _target_entity(self):
        entity_id = self.coordinator.player_entity_id()
        component = self.hass.data.get("entity_components", {}).get("media_player")
        return component.get_entity(entity_id) if component and entity_id else None

    @property
    def extra_state_attributes(self) -> dict:
        target = self._target()
        attributes = {
            "party_player": target.entity_id if target else None,
            "max_volume": self.coordinator.max_volume,
        }
        if target:
            attributes.update({key: target.attributes[key] for key in _MIRRORED if key in target.attributes})
        return attributes

    @property
    def media_title(self):
        target = self._target()
        return target.attributes.get("media_title") if target else None

    @property
    def media_artist(self):
        target = self._target()
        return target.attributes.get("media_artist") if target else None

    @property
    def media_album_name(self):
        target = self._target()
        return target.attributes.get("media_album_name") if target else None

    async def _command(self, service: str, data: dict | None = None, ma_command: str | None = None, **ma_args):
        target = self._target()
        if target is not None:
            await self.hass.services.async_call(
                "media_player", service, {ATTR_ENTITY_ID: target.entity_id, **(data or {})}, blocking=True,
            )
            return
        try:
            await self.coordinator.api.command(
                ma_command or f"players/cmd/{service.removeprefix('media_')}",
                player_id=self.coordinator.data.player_id, **ma_args,
            )
        except MusicAssistantError as err:
            raise HomeAssistantError(str(err)) from err

    async def async_media_play(self) -> None:
        await self._command("media_play", ma_command="players/cmd/play")

    async def async_media_pause(self) -> None:
        await self._command("media_pause", ma_command="players/cmd/pause")

    async def async_media_stop(self) -> None:
        await self._command("media_stop", ma_command="players/cmd/stop")

    async def async_media_play_pause(self) -> None:
        await self._command("media_play_pause", ma_command="players/cmd/play_pause")

    async def async_media_next_track(self) -> None:
        await self._command("media_next_track", ma_command="players/cmd/next")

    async def async_media_previous_track(self) -> None:
        await self._command("media_previous_track", ma_command="players/cmd/previous")

    async def async_set_volume_level(self, volume: float) -> None:
        volume = min(volume, self.coordinator.max_volume)
        await self._command("volume_set", {"volume_level": volume},
                            ma_command="players/cmd/volume_set", volume_level=round(volume * 100))

    async def async_mute_volume(self, mute: bool) -> None:
        await self._command("volume_mute", {"is_volume_muted": mute},
                            ma_command="players/cmd/volume_mute", muted=mute)

    async def async_volume_up(self) -> None:
        await self.async_set_volume_level(min(1.0, (self.volume_level or 0) + 0.05))

    async def async_volume_down(self) -> None:
        await self.async_set_volume_level(max(0.0, (self.volume_level or 0) - 0.05))

    @callback
    def _follow(self) -> None:
        """Mirror the current party player; re-target when the party moves."""
        entity_id = self.coordinator.player_entity_id()
        if entity_id == self._followed:
            return
        if self._unsub_follow:
            self._unsub_follow()
            self._unsub_follow = None
        self._followed = entity_id
        if entity_id:
            self._unsub_follow = async_track_state_change_event(self.hass, [entity_id], self._player_changed)

    @callback
    def _player_changed(self, event: Event) -> None:
        new = event.data.get("new_state")
        volume = new.attributes.get("volume_level") if new else None
        if isinstance(volume, (int, float)) and volume > self.coordinator.max_volume + 0.005:
            # Someone turned it up on the speaker or in the app: back to the limit.
            self.hass.async_create_task(self.async_set_volume_level(self.coordinator.max_volume))
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        self._follow()
        super()._handle_coordinator_update()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._follow()
        self.async_on_remove(lambda: self._unsub_follow and self._unsub_follow())

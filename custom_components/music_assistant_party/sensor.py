"""The link guests open to join the party."""
from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import PartyCoordinator
from .media_player import device_info


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([PartyLinkSensor(entry.runtime_data, entry)])


class PartyLinkSensor(CoordinatorEntity[PartyCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_name = "Guest link"
    _attr_icon = "mdi:link-variant"

    def __init__(self, coordinator: PartyCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_guest_link"
        self._attr_device_info = device_info(entry)

    @property
    def available(self) -> bool:
        return super().available and bool(self.coordinator.data and self.coordinator.data.guest_url)

    @property
    def native_value(self) -> str | None:
        url = self.coordinator.data.guest_url if self.coordinator.data else None
        return url[:255] if url else None

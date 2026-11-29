"""A QR code for the guest link, drawn here; the link never goes to a QR web service."""
from __future__ import annotations

import io

import segno
from homeassistant.components.image import ImageEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .coordinator import PartyCoordinator
from .media_player import device_info


def render_qr(text: str) -> bytes:
    buffer = io.BytesIO()
    segno.make(text, error="m", micro=False).save(buffer, kind="png", scale=12, border=4)
    return buffer.getvalue()


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([PartyQrImage(hass, entry.runtime_data, entry)])


class PartyQrImage(CoordinatorEntity[PartyCoordinator], ImageEntity):
    _attr_has_entity_name = True
    _attr_name = "Guest QR code"
    _attr_content_type = "image/png"
    _attr_icon = "mdi:qrcode"

    def __init__(self, hass: HomeAssistant, coordinator: PartyCoordinator, entry: ConfigEntry) -> None:
        CoordinatorEntity.__init__(self, coordinator)
        ImageEntity.__init__(self, hass)
        self._attr_unique_id = f"{entry.entry_id}_guest_qr"
        self._attr_device_info = device_info(entry)
        self._url: str | None = None
        self._image: bytes | None = None

    @property
    def available(self) -> bool:
        return super().available and self._image is not None

    async def async_image(self) -> bytes | None:
        return self._image

    async def _async_redraw(self) -> None:
        url = self.coordinator.data.guest_url if self.coordinator.data else None
        if url == self._url:
            return
        self._url = url
        self._image = await self.hass.async_add_executor_job(render_qr, url) if url else None
        self._attr_image_last_updated = dt_util.utcnow()
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        self.hass.async_create_task(self._async_redraw())

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        await self._async_redraw()

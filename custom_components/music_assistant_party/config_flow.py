"""Connect to a Music Assistant server; set the party volume limit."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import AuthenticationError, MusicAssistantApi, MusicAssistantError
from .const import CONF_MAX_VOLUME, CONF_TOKEN, CONF_URL, DEFAULT_MAX_VOLUME, DEFAULT_URL, DOMAIN

_TOKEN = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


class MusicAssistantPartyConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One entry per Music Assistant server."""

    VERSION = 1

    def _suggested_url(self) -> str:
        # The Music Assistant integration, if set up, already knows the server.
        for entry in self.hass.config_entries.async_entries("music_assistant"):
            if url := entry.data.get("url"):
                return str(url)
        return DEFAULT_URL

    async def _async_check(self, url: str, token: str) -> str | None:
        api = MusicAssistantApi(async_get_clientsession(self.hass), url, token)
        try:
            await api.party()
        except AuthenticationError:
            return "invalid_auth"
        except MusicAssistantError:
            return "cannot_connect"
        return None

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        errors = {}
        if user_input is not None:
            url = user_input[CONF_URL].strip().rstrip("/")
            await self.async_set_unique_id(url)
            self._abort_if_unique_id_configured()
            if not (error := await self._async_check(url, user_input[CONF_TOKEN])):
                return self.async_create_entry(
                    title="Music Assistant Party",
                    data={CONF_URL: url, CONF_TOKEN: user_input[CONF_TOKEN].strip()},
                    options={CONF_MAX_VOLUME: DEFAULT_MAX_VOLUME},
                )
            errors["base"] = error
        return self.async_show_form(step_id="user", errors=errors, data_schema=vol.Schema({
            vol.Required(CONF_URL, default=(user_input or {}).get(CONF_URL, self._suggested_url())): str,
            vol.Required(CONF_TOKEN): _TOKEN,
        }))

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None):
        entry = self._get_reauth_entry()
        errors = {}
        if user_input is not None:
            if not (error := await self._async_check(entry.data[CONF_URL], user_input[CONF_TOKEN])):
                return self.async_update_reload_and_abort(
                    entry, data={**entry.data, CONF_TOKEN: user_input[CONF_TOKEN].strip()}
                )
            errors["base"] = error
        return self.async_show_form(step_id="reauth_confirm", errors=errors,
                                    data_schema=vol.Schema({vol.Required(CONF_TOKEN): _TOKEN}))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return MusicAssistantPartyOptionsFlow()


class MusicAssistantPartyOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        if user_input is not None:
            return self.async_create_entry(title="", data={CONF_MAX_VOLUME: int(user_input[CONF_MAX_VOLUME])})
        current = self.config_entry.options.get(CONF_MAX_VOLUME, DEFAULT_MAX_VOLUME)
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            vol.Required(CONF_MAX_VOLUME, default=current): selector.NumberSelector(
                selector.NumberSelectorConfig(min=5, max=100, step=5, unit_of_measurement="%",
                                              mode=selector.NumberSelectorMode.SLIDER)),
        }))

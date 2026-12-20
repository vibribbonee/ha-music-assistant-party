"""The party integration against a simulated Music Assistant server."""
from __future__ import annotations

import io
import json

import pytest
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

from custom_components.music_assistant_party.const import DOMAIN

URL = "http://ma.test:8095"
PLAYER = "up_kitchen"
LINK = "https://example.com/join/abc"
PARTY = "media_player.music_assistant_party"


class FakeServer:
    """Answers party/player, party/url and player commands; remembers what it was sent."""

    def __init__(self, status=200):
        self.status = status
        self.commands: list[dict] = []
        self.player = PLAYER
        self.link = LINK

    async def __call__(self, method, url, data):
        body = json.loads(data) if isinstance(data, (str, bytes)) else data
        self.commands.append(body)
        result = {"party/player": self.player, "party/url": self.link}.get(body["command"])
        return AiohttpClientMockResponse(method, url, status=self.status, json={"result": result})


@pytest.fixture
def server(aioclient_mock):
    fake = FakeServer()
    aioclient_mock.post(f"{URL}/api", side_effect=fake)
    return fake


def _ma_player(hass, state="playing", volume=0.4):
    """The entity the Music Assistant integration has for the party player."""
    er.async_get(hass).async_get_or_create("media_player", "music_assistant", PLAYER,
                                           suggested_object_id="kitchen")
    hass.states.async_set("media_player.kitchen", state, {
        "volume_level": volume, "media_title": "Song", "media_artist": "Band",
    })


async def _setup(hass, max_volume=100):
    entry = MockConfigEntry(domain=DOMAIN, data={"url": URL, "token": "t"}, options={"max_volume": max_volume})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_setup_from_the_ui(hass, server):
    MockConfigEntry(domain="music_assistant", data={"url": URL}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    schema = {str(key): key.default() for key in result["data_schema"].schema if callable(getattr(key, "default", None))}
    assert schema["url"] == URL, "the address comes from the Music Assistant integration"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": URL, "token": "secret"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert server.commands[0]["command"] == "party/player"


async def test_wrong_token_and_unreachable_server(hass, aioclient_mock):
    import aiohttp

    aioclient_mock.post(f"{URL}/api", side_effect=FakeServer(status=401))
    aioclient_mock.post("http://nowhere.test/api", exc=aiohttp.ClientConnectionError())
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": URL, "token": "bad"})
    assert result["errors"] == {"base": "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "http://nowhere.test", "token": "x"})
    assert result["errors"] == {"base": "cannot_connect"}


async def test_follows_the_party_player_with_link_and_local_qr(hass, hass_client, server):
    _ma_player(hass)
    await _setup(hass)
    party = hass.states.get(PARTY)
    assert party.state == "playing"
    assert party.attributes["media_title"] == "Song" and party.attributes["party_player"] == "media_player.kitchen"
    assert hass.states.get("sensor.music_assistant_party_guest_link").state == LINK

    client = await hass_client()
    qr = hass.states.get("image.music_assistant_party_guest_qr_code")
    response = await client.get(qr.attributes["entity_picture"])
    body = await response.read()
    assert body.startswith(b"\x89PNG")
    segno = pytest.importorskip("segno")
    pil = pytest.importorskip("PIL.Image")
    image = pil.open(io.BytesIO(body)).convert("1")
    assert image.size[0] == (len(segno.make(LINK, error="m", micro=False).matrix) + 8) * 12, "drawn locally from the link"

    hass.states.async_set("media_player.kitchen", "paused", {"volume_level": 0.4, "media_title": "Other"})
    await hass.async_block_till_done()
    assert hass.states.get(PARTY).state == "paused", "follows the player live"


async def test_volume_is_capped_even_when_raised_on_the_speaker(hass, server):
    from unittest.mock import AsyncMock, patch

    from custom_components.music_assistant_party.media_player import PartyPlayer

    _ma_player(hass, volume=0.3)
    await _setup(hass, max_volume=50)
    with patch.object(PartyPlayer, "_command", AsyncMock()) as command:
        await hass.services.async_call("media_player", "volume_set",
                                       {"entity_id": PARTY, "volume_level": 0.9}, blocking=True)
        assert command.call_args.args[1] == {"volume_level": 0.5}

        command.reset_mock()
        hass.states.async_set("media_player.kitchen", "playing", {"volume_level": 0.8})
        await hass.async_block_till_done()
        assert command.call_args.args[1] == {"volume_level": 0.5}, "turned back down to the limit"

        command.reset_mock()
        hass.states.async_set("media_player.kitchen", "playing", {"volume_level": 0.45})
        await hass.async_block_till_done()
        command.assert_not_called()


async def test_works_without_the_music_assistant_integration(hass, server):
    await _setup(hass)
    assert hass.states.get(PARTY).state == "idle"
    await hass.services.async_call("media_player", "media_next_track", {"entity_id": PARTY}, blocking=True)
    await hass.services.async_call("media_player", "volume_set", {"entity_id": PARTY, "volume_level": 0.25},
                                   blocking=True)
    sent = [c for c in server.commands if c["command"].startswith("players/cmd/")]
    assert sent[0] == {**sent[0], "command": "players/cmd/next", "args": {"player_id": PLAYER}}
    assert sent[1]["args"] == {"player_id": PLAYER, "volume_level": 25}


async def test_no_party_running(hass, server):
    server.player = None
    server.link = None
    await _setup(hass)
    assert hass.states.get(PARTY).state == "unavailable"
    assert hass.states.get("sensor.music_assistant_party_guest_link").state == "unavailable"


async def test_a_revoked_token_asks_for_a_new_one(hass, aioclient_mock):
    aioclient_mock.post(f"{URL}/api", side_effect=FakeServer(status=401))
    entry = MockConfigEntry(domain=DOMAIN, data={"url": URL, "token": "old"})
    entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    flows = hass.config_entries.flow.async_progress()
    assert [flow["context"]["source"] for flow in flows] == ["reauth"]


async def test_unloads_cleanly_and_sets_up_again(hass, server):
    from homeassistant.config_entries import ConfigEntryState

    entry = await _setup(hass)
    assert hass.states.get(PARTY).state == "idle"
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert hass.states.get(PARTY).state == "unavailable"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(PARTY).state == "idle"

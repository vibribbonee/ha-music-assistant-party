"""Talk to a Music Assistant server's JSON API."""
from __future__ import annotations

import asyncio
import itertools

import aiohttp

_IDS = itertools.count(1)


class MusicAssistantError(Exception):
    """The server could not be reached or refused the request."""


class AuthenticationError(MusicAssistantError):
    """The token was not accepted."""


class MusicAssistantApi:
    """Commands over ``POST {url}/api``, the same API the Music Assistant app uses."""

    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self.url = url.rstrip("/")
        token = token.strip()
        self._auth = token if token.lower().startswith("bearer ") else f"Bearer {token}"

    async def command(self, command: str, **args):
        payload = {"message_id": f"party-{next(_IDS)}", "command": command, "args": args}
        try:
            async with self._session.post(
                f"{self.url}/api", json=payload,
                headers={"Authorization": self._auth, "Accept": "application/json"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as response:
                if response.status in (401, 403):
                    raise AuthenticationError("Music Assistant did not accept the token")
                if response.status >= 400:
                    raise MusicAssistantError(f"Music Assistant answered {response.status}")
                data = await response.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as err:
            raise MusicAssistantError(f"Could not reach Music Assistant at {self.url}") from err
        # Replies come either bare or wrapped as {"result": ...}.
        if isinstance(data, dict) and "error_code" in data:
            raise MusicAssistantError(str(data.get("details") or data["error_code"]))
        if isinstance(data, dict) and "result" in data:
            return data["result"]
        return data

    async def party(self) -> tuple[str | None, str | None]:
        """(party player ID, guest link); None for what the server does not have."""
        player = await self.command("party/player")
        url = await self.command("party/url")
        return (str(player) if player else None), (str(url) if url else None)

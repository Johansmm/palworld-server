import asyncio

import aiohttp

from docker import Docker, container_env

CONTAINER = "palworld"


class Server:
    """The game server: the palworld container (through Docker) and its REST API."""

    def __init__(self, docker: Docker, rest_url: str, password: str):
        self._docker = docker
        self._session = docker.session
        self._rest = rest_url
        self._auth = {"Authorization": aiohttp.encode_basic_auth("admin", password)}

    async def is_running(self) -> bool:
        return (await self._docker.inspect(CONTAINER))["State"]["Running"]

    async def ports(self) -> tuple[str, str]:
        """(game port on this PC, port to use from the internet), read from the container.

        The internet port is PUBLIC_PORT (.env): set it when the router forwards another
        external port to the game port; the image defaults it to the game port.
        """
        container = await self._docker.inspect(CONTAINER)
        bindings = container["HostConfig"]["PortBindings"]
        local = next(b[0]["HostPort"] for key, b in bindings.items() if key.endswith("/udp"))
        return local, container_env(container).get("PUBLIC_PORT") or local

    async def start(self) -> None:
        await self._docker.post(f"{CONTAINER}/start")

    async def stop(self) -> None:
        # The image saves and shuts down on SIGTERM; compose gives it 2 minutes.
        await self._docker.post(f"{CONTAINER}/stop?t=120", timeout=aiohttp.ClientTimeout(total=180))

    async def save(self) -> bool:
        """Ask the server to write the world to disk; False if the REST API doesn't answer."""
        try:
            async with self._session.post(
                f"{self._rest}/save", headers=self._auth, timeout=aiohttp.ClientTimeout(total=60)
            ) as resp:
                return resp.ok
        except (TimeoutError, aiohttp.ClientError):
            return False

    async def players(self) -> list[dict] | None:
        """Players online, or None when the REST API is not reachable (stopped or starting)."""
        try:
            async with self._session.get(
                f"{self._rest}/players", headers=self._auth, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                resp.raise_for_status()
                return (await resp.json())["players"]
        except (TimeoutError, aiohttp.ClientError):
            return None

    async def wait_ready(self, timeout: float) -> bool:
        """Wait until the REST API answers; the first start or an update can take minutes."""
        try:
            async with asyncio.timeout(timeout):
                while await self.players() is None:
                    await asyncio.sleep(5)
                return True
        except TimeoutError:
            return False

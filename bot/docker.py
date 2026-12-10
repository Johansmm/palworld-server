import aiohttp


class Docker:
    """The Docker API, through the proxy. Address containers by name: the proxy only allows
    the names in its rules."""

    def __init__(self, session: aiohttp.ClientSession, url: str):
        self.session = session
        self.url = url

    async def inspect(self, name: str) -> dict:
        async with self.session.get(f"{self.url}/containers/{name}/json") as resp:
            resp.raise_for_status()
            return await resp.json()

    async def post(self, path: str, **kwargs) -> None:
        async with self.session.post(f"{self.url}/containers/{path}", **kwargs) as resp:
            # 304: already in that state.
            if resp.status != 304:
                resp.raise_for_status()

    async def wait(self, name: str, timeout: float) -> int:
        """Exit code of the container, once it has stopped."""
        async with self.session.post(
            f"{self.url}/containers/{name}/wait", timeout=aiohttp.ClientTimeout(total=timeout)
        ) as resp:
            resp.raise_for_status()
            return (await resp.json())["StatusCode"]


def container_env(container: dict) -> dict[str, str]:
    return dict(var.split("=", 1) for var in container["Config"]["Env"])

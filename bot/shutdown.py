from docker import Docker, container_env

# compose.yaml's pc-shutdown service: the bot can start it, not change what it runs.
CONTAINER = "palbot-shutdown"


async def request(docker: Docker, timeout: float = 30) -> str:
    """Run the shutdown container and translate its exit code."""
    await docker.post(f"{CONTAINER}/start")
    try:
        code = await docker.wait(CONTAINER, timeout)
    except TimeoutError:
        return f"error: no answer from Windows after {timeout:g} s, the PC may still shut down"
    match code:
        case 0:
            delay = container_env(await docker.inspect(CONTAINER))["SHUTDOWN_DELAY"]
            return f"the PC shuts down in {delay} seconds"
        case 10:
            return "refused: someone is logged in to Windows, or it couldn't be checked"
        case _:
            return f"error: shutdown container exited with {code}"

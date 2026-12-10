import pytest

import shutdown


@pytest.mark.parametrize(
    ("exit_code", "answer"),
    [
        pytest.param(0, "the PC shuts down in 45 seconds", id="shutting-down"),
        pytest.param(10, "refused: someone is logged in to Windows", id="refused"),
        pytest.param(1, "error: shutdown container exited with 1", id="shutdown-failed"),
        pytest.param(None, "error: no answer from Windows after 0.1 s", id="no-answer"),
    ],
)
async def test_request_translates_the_container_exit_code(
    exit_code, answer, apis, docker, proxy_rules
):
    apis.shutdown_code = exit_code
    assert (await shutdown.request(docker, timeout=0.1)).startswith(answer)
    assert all(proxy_rules[method].fullmatch(path) for method, path in apis.calls)

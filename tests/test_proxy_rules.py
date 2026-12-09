import pytest


@pytest.mark.parametrize(
    ("method", "path", "allowed"),
    [
        pytest.param("GET", "/v1.44/containers/palworld/json", True, id="inspect-palworld"),
        pytest.param("POST", "/v1.44/containers/palworld/start", True, id="start-palworld"),
        pytest.param("POST", "/v1.44/containers/palworld/stop", True, id="stop-palworld"),
        pytest.param("POST", "/containers/palworld/stop", True, id="unversioned-stop"),
        pytest.param("GET", "/v1.44/containers/json", False, id="list-containers"),
        pytest.param("GET", "/v1.44/containers/palbot/json", False, id="inspect-other"),
        pytest.param("POST", "/v1.44/containers/palbot/stop", False, id="stop-other"),
        pytest.param("POST", "/v1.44/containers/palworld/kill", False, id="kill-palworld"),
        pytest.param("POST", "/v1.44/containers/palworld/exec", False, id="exec-palworld"),
        pytest.param("POST", "/v1.44/containers/palworldx/start", False, id="name-prefix"),
        pytest.param("DELETE", "/v1.44/containers/palworld", False, id="remove-palworld"),
    ],
)
def test_proxy_allows_only_palworld_control(method, path, allowed, proxy_rules):
    rule = proxy_rules.get(method)
    assert bool(rule and rule.fullmatch(path)) is allowed

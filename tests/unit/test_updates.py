import hashlib
import io
import json
import tomllib
from pathlib import Path
from urllib.error import HTTPError

import pytest

from max_pump_sprite_studio import __version__
from max_pump_sprite_studio.infrastructure import updates


class Response(io.BytesIO):
    def geturl(self):
        return updates.RELEASES + "/tag/v12.0.0"


def release(content=b"new"):
    asset = {
        "name": updates.platform_asset(),
        "size": len(content),
        "digest": "sha256:" + hashlib.sha256(content).hexdigest(),
    }
    return {"draft": False, "prerelease": False, "tag_name": "v12.0.0", "assets": [asset]}


def test_select_release():
    name = updates.platform_asset()
    assert updates.asset_name("win32", "AMD64").endswith("Windows-x64.exe")
    assert updates.asset_name("linux", "aarch64").endswith("Linux-arm64")
    assert updates.asset_name("darwin", "arm64").endswith("macOS-arm64")
    assert updates.select_release(release(), name, "12.0.1") is None
    assert (
        updates.select_release(release(), name, "2.10.1").url
        == updates.RELEASES + "/download/v12.0.0/" + name
    )
    for changes in (
        {"tag_name": "../v12.0.0"},
        {"draft": True},
        {"prerelease": True},
        {"assets": []},
        {"assets": [{"name": name, "size": 1}]},
    ):
        with pytest.raises(ValueError):
            updates.select_release(release() | changes, name)
    path = Path(__file__).resolve().parents[2] / "pyproject.toml"
    if path.exists():
        assert __version__ == tomllib.loads(path.read_text("utf8"))["project"]["version"]


def test_rate_limit(monkeypatch):
    def request(url, timeout):
        if not isinstance(url, str):
            raise HTTPError(updates.API, 403, "limit", {}, None)
        if url.endswith("/latest"):
            return Response()
        assert url.endswith(updates.platform_asset() + ".json")
        return Response(json.dumps(release()["assets"][0]).encode())

    monkeypatch.setattr(updates, "urlopen", request)
    assert updates.latest() == release()


def test_verified_install_and_cancel(tmp_path, monkeypatch):
    target = tmp_path / "Studio.exe"
    target.write_bytes(b"old")
    new = updates.select_release(release(), updates.platform_asset())

    def cancel(*args):
        raise InterruptedError

    for data in (b"bad", b"x", b"extra"):
        monkeypatch.setattr(updates, "urlopen", lambda *a, **kw: Response(data))
        with pytest.raises(ValueError):
            updates.install(new, target, lambda *a: None)
        assert target.read_bytes() == b"old"
    monkeypatch.setattr(updates, "urlopen", lambda *a, **kw: Response(b"new"))
    with pytest.raises(InterruptedError):
        updates.install(new, target, cancel)
    assert list(tmp_path.iterdir()) == [target]
    backup = updates.install(new, target, lambda *a: None)
    assert target.read_bytes() == b"new" and backup.read_bytes() == b"old"


def test_failed_promotion_keeps_binary(tmp_path):
    target = tmp_path / "Studio"
    target.write_bytes(b"old")
    with pytest.raises(OSError):
        updates.swap_binary(target, tmp_path / "missing")
    assert target.read_bytes() == b"old"
